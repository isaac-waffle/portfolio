"""Cleaning steps. One step = {"op": ..., "col": ...}. Never mutates the input; returns a new frame plus the Python and SQL that do the same."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .i18n import tr
from .profile import iqr_bounds

OPS = {
    "dedupe": "Drop duplicate rows",
    "dedupe_key": "Dedupe by key (keep first)",
    "fill_median": "Fill blanks with median",
    "fill_mode": "Fill blanks with mode",
    "drop_na": "Drop rows with blanks",
    "clip_iqr": "Clip outliers to IQR",
    "drop_negative": "Drop negative rows",
    "to_date": "Convert to date",
    "drop_col": "Drop column",
}
NEEDS_COL = set(OPS) - {"dedupe"}
FIX_TO_OP = {"drop duplicates": "dedupe", "dedupe by key": "dedupe_key", "fill median": "fill_median", "fill mode": "fill_mode",
             "drop column": "drop_col", "clip to IQR": "clip_iqr", "drop negative rows": "drop_negative",
             "convert to date": "to_date"}
EXPLAIN = {
    "dedupe": "Keeps the first of every group of identical rows.",
    "dedupe_key": "Keeps the first row for each key value, even if other columns differ.",
    "fill_median": "Replaces blanks with the column's median, which outliers barely move.",
    "fill_mode": "Replaces blanks with the most common value.",
    "drop_na": "Removes every row where this column is blank.",
    "clip_iqr": "Values below Q1 - 1.5 IQR or above Q3 + 1.5 IQR are set to those limits; rows are kept.",
    "drop_negative": "Removes rows where this column is below zero.",
    "to_date": "Parses the text as dates; text that is not a date becomes blank.",
    "drop_col": "Removes the column from the table.",
}


def step_for_fix(fix: str, col: str) -> dict | None:
    op = FIX_TO_OP.get(fix)
    if op is None:
        return None
    return {"op": op} if op == "dedupe" else {"op": op, "col": col}


def changed_rows(before: pd.DataFrame, after: pd.DataFrame, step: dict, limit: int = 8) -> pd.DataFrame:
    """Rows a step removed, or the rows whose value it changed shown as before -> after."""
    gone = before.index.difference(after.index)
    if len(gone):
        return before.loc[gone].head(limit)
    c = step.get("col")
    if not c or c not in before.columns or c not in after.columns:
        return before.head(0)
    a, b = before[c], after[c].reindex(before.index)
    diff = ~((a == b) | (a.isna() & b.isna()))
    if step["op"] == "to_date":
        diff = a.notna()
    return pd.DataFrame({f"{c} (before)": a[diff], f"{c} (after)": b[diff]}).head(limit)


@dataclass(frozen=True)
class Result:
    df: pd.DataFrame
    python: str
    sql: str
    note: str


def _q(c: str) -> str:
    return '"' + c.replace('"', '""') + '"'


def _lit(v) -> str:
    return "'" + str(v).replace("'", "''") + "'" if isinstance(v, str) else repr(round(float(v), 4))


def _select(cols, replace: dict[str, str] | None = None, src: str = "prev") -> str:
    rep = replace or {}
    return "SELECT " + ", ".join(f"{rep[c]} AS {_q(c)}" if c in rep else _q(c) for c in cols) + f" FROM {src}"


def apply_step(df: pd.DataFrame, step: dict) -> Result:
    op, c = step["op"], step.get("col")
    cols = list(df.columns)
    if op in NEEDS_COL and c not in df.columns:
        return Result(df, f"# skipped: no column '{c}'", f"-- skipped: no column {c}\n{_select(cols)}", tr("no column '{c}', skipped", c=c))
    if op == "dedupe":
        out = df.drop_duplicates()
        return Result(out, "df = df.drop_duplicates()", "SELECT DISTINCT * FROM prev", tr("removed {n} rows", n=len(df) - len(out)))
    if op == "dedupe_key":
        out = df.drop_duplicates(subset=c, keep="first")
        inner = f"(SELECT *, ROW_NUMBER() OVER (PARTITION BY {_q(c)}) AS rn FROM prev)"
        sql = _select(cols, src=inner) + " WHERE rn = 1"
        return Result(out, f"df = df.drop_duplicates(subset='{c}', keep='first')", sql, tr("removed {n} rows", n=len(df) - len(out)))
    if op == "fill_median":
        v = float(pd.to_numeric(df[c], errors="coerce").median())
        out = df.assign(**{c: df[c].fillna(v)})
        return Result(out, f"df['{c}'] = df['{c}'].fillna(df['{c}'].median())  # = {v:,.4g}",
                      _select(cols, {c: f"COALESCE({_q(c)}, {_lit(v)})"}), tr("{n} blanks filled with {v}", n=int(df[c].isna().sum()), v=f"{v:,.4g}"))
    if op == "fill_mode":
        mode = df[c].mode(dropna=True)
        v = mode.iloc[0] if not mode.empty else ""
        out = df.assign(**{c: df[c].fillna(v)})
        return Result(out, f"df['{c}'] = df['{c}'].fillna(df['{c}'].mode()[0])  # = {v!r}",
                      _select(cols, {c: f"COALESCE({_q(c)}, {_lit(v)})"}), tr("{n} blanks filled with {v}", n=int(df[c].isna().sum()), v=v))
    if op == "drop_na":
        out = df.dropna(subset=[c])
        return Result(out, f"df = df.dropna(subset=['{c}'])", f"SELECT * FROM prev WHERE {_q(c)} IS NOT NULL",
                      tr("removed {n} rows", n=len(df) - len(out)))
    if op == "clip_iqr":
        lo, hi = iqr_bounds(df[c].dropna())
        out = df.assign(**{c: df[c].clip(lo, hi)})
        n = int(((df[c] < lo) | (df[c] > hi)).sum())
        py = (f"q1, q3 = df['{c}'].quantile([.25, .75])\niqr = q3 - q1\n"
              f"df['{c}'] = df['{c}'].clip(q1 - 1.5 * iqr, q3 + 1.5 * iqr)  # {lo:,.4g} ~ {hi:,.4g}")
        sql = _select(cols, {c: f"MIN(MAX({_q(c)}, {_lit(lo)}), {_lit(hi)})"})
        return Result(out, py, sql, tr("{n} values clipped into {lo} – {hi}", n=n, lo=f"{lo:,.4g}", hi=f"{hi:,.4g}"))
    if op == "drop_negative":
        out = df[~(df[c] < 0)]
        return Result(out, f"df = df[~(df['{c}'] < 0)]", f"SELECT * FROM prev WHERE {_q(c)} IS NULL OR {_q(c)} >= 0",
                      tr("removed {n} rows", n=len(df) - len(out)))
    if op == "to_date":
        out = df.assign(**{c: pd.to_datetime(df[c], errors="coerce")})
        return Result(out, f"df['{c}'] = pd.to_datetime(df['{c}'], errors='coerce')",
                      _select(cols, {c: f"DATE({_q(c)})"}), tr("now a date column"))
    if op == "drop_col":
        out = df.drop(columns=[c])
        return Result(out, f"df = df.drop(columns=['{c}'])", _select([x for x in cols if x != c]), tr("dropped '{c}'", c=c))
    raise ValueError(f"unknown cleaning step: {op}")


def apply_steps(df: pd.DataFrame, steps: list[dict], table: str = "raw") -> tuple[pd.DataFrame, list[Result], str]:
    """Apply steps in order: (final frame, per-step results, one SQL query chaining the steps as CTEs)."""
    results, cur = [], df
    for s in steps:
        r = apply_step(cur, s)
        results.append(r)
        cur = r.df
    if not results:
        return cur, results, f"SELECT * FROM {table};"
    ctes = []
    for i, r in enumerate(results, 1):
        src = table if i == 1 else f"step{i - 1}"
        body = r.sql.replace("FROM prev", f"FROM {src}")
        ctes.append(f"step{i} AS (\n  {body}\n)")
    return cur, results, "WITH " + ",\n".join(ctes) + f"\nSELECT * FROM step{len(results)};"


def suggest_steps(issue_table: pd.DataFrame) -> list[dict]:
    """Turn the issue table's suggested fixes into cleaning steps."""
    m = {k: v for k, v in FIX_TO_OP.items() if v != "dedupe_key"}  # key dedupe is a choice, not automatic
    out = []
    for _, r in issue_table.iterrows():
        op = m.get(r["fix"])
        if op is None:
            continue
        step = {"op": op} if op == "dedupe" else {"op": op, "col": r["column"]}
        if step not in out:
            out.append(step)
    order = ["dedupe", "drop_negative", "clip_iqr", "fill_median", "fill_mode", "to_date", "drop_col"]
    return sorted(out, key=lambda s: order.index(s["op"]))
