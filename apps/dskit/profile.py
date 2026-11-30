"""Overview, issue finder and table joins. Every function returns new frames/lists and leaves inputs alone."""
from __future__ import annotations

import pandas as pd
from pandas.api import types as pt

from .i18n import tr

NUM, CAT, DATE, ID, TEXT = "numeric", "category", "date", "id", "text"
KINDS = (NUM, CAT, DATE, ID, TEXT)


def _looks_date(s: pd.Series) -> bool:
    if pt.is_datetime64_any_dtype(s):
        return True
    if not (pt.is_string_dtype(s) or pt.is_object_dtype(s)):
        return False
    sample = s.dropna().astype(str).head(50)
    if sample.empty or not sample.str.match(r"^\d{4}-\d{1,2}-\d{1,2}").all():
        return False
    return pd.to_datetime(sample, errors="coerce").notna().all()


def kind(s: pd.Series) -> str:
    """What a column is: numeric / category / date / id / text."""
    name = str(s.name).lower()
    n, nu = len(s.dropna()), s.nunique(dropna=True)
    if _looks_date(s):
        return DATE
    if name == "id" or name.endswith("_id"):
        return ID
    if name.endswith("id") and nu >= 0.5 * max(n, 1):
        return ID
    if pt.is_bool_dtype(s):
        return CAT
    if pt.is_numeric_dtype(s):
        return CAT if nu <= 2 else NUM
    if nu <= max(20, 0.05 * n):
        return CAT
    return TEXT


def overview(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for c in df.columns:
        s = df[c]
        miss = int(s.isna().sum())
        rows.append({"column": c, "kind": kind(s), "dtype": str(s.dtype), "missing": miss,
                     "missing %": round(100 * miss / max(len(s), 1), 1), "unique": int(s.nunique(dropna=True)),
                     "examples": ", ".join(map(str, s.dropna().unique()[:3]))})
    return pd.DataFrame(rows)


def iqr_bounds(s: pd.Series, k: float = 1.5) -> tuple[float, float]:
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    return float(q1 - k * (q3 - q1)), float(q3 + k * (q3 - q1))


def _issue(typ: str, level: str, col: str, msg: str, fix: str) -> dict:
    return {"severity": level, "column": col, "issue": msg, "fix": fix, "type": typ}


def _column_issues(df: pd.DataFrame, c: str) -> list[dict]:
    s, k, out = df[c], kind(df[c]), []
    miss = s.isna().mean()
    if miss > 0:
        out.append(_issue("missing", "high" if miss > 0.3 else "medium", c, tr("{p:.1%} missing", p=miss),
                          "drop column" if miss > 0.5 else ("fill median" if k == NUM else "fill mode")))
    if s.nunique(dropna=True) <= 1:
        out.append(_issue("constant", "medium", c, tr("only one value, carries no information"), "drop column"))
    if k == NUM:
        lo, hi = iqr_bounds(s.dropna())
        n_out = int(((s < lo) | (s > hi)).sum())
        if n_out and n_out <= 0.05 * len(s.dropna()):
            out.append(_issue("outliers", "medium", c, tr("{n} outliers (outside {lo:,.1f} – {hi:,.1f})", n=n_out, lo=lo, hi=hi), "clip to IQR"))
        elif n_out:
            out.append(_issue("clusters", "low", c, tr("{p:.0%} outside IQR, likely several clusters rather than outliers", p=n_out / len(s.dropna())),
                              "check a chart"))
        if (s < 0).any() and (s.dropna() >= 0).mean() > 0.95:
            out.append(_issue("negative", "medium", c, tr("{n} negative values in a mostly positive column", n=int((s < 0).sum())),
                              "drop negative rows"))
    if k == DATE and not pt.is_datetime64_any_dtype(s):
        out.append(_issue("date_text", "low", c, tr("dates stored as text"), "convert to date"))
    if k == TEXT and s.nunique() > 0.9 * len(s.dropna()):
        out.append(_issue("high_card", "low", c, tr("almost every value is different, hard to use in a model"), "drop column"))
    return out


def issues(df: pd.DataFrame, key: str | None = None) -> pd.DataFrame:
    out = []
    n_dup = int(df.duplicated().sum())
    if n_dup:
        out.append(_issue("dup_rows", "high", "(all rows)", tr("{n} exact duplicate rows", n=n_dup), "drop duplicates"))
    if key and key in df.columns:
        n_key = int(df[key].duplicated().sum())
        if n_key > n_dup:
            out.append(_issue("dup_key", "high", key, tr("{n} rows share a key (with different content)", n=n_key), "dedupe by key"))
    for c in df.columns:
        out.extend(_column_issues(df, c))
    order = {"high": 0, "medium": 1, "low": 2}
    res = pd.DataFrame(out, columns=["severity", "column", "issue", "fix", "type"])
    return res.sort_values("severity", key=lambda s: s.map(order), kind="stable").reset_index(drop=True)


def affected_rows(df: pd.DataFrame, typ: str, col: str) -> pd.DataFrame:
    """The rows behind an issue, so the user can see what it looks like."""
    if typ == "dup_rows":
        return df[df.duplicated(keep=False)].sort_values(list(df.columns))
    if typ == "dup_key":
        return df[df[col].duplicated(keep=False)].sort_values(col)
    s = df[col]
    if typ == "missing":
        return df[s.isna()]
    if typ in ("outliers", "clusters"):
        lo, hi = iqr_bounds(s.dropna())
        return df[(s < lo) | (s > hi)].sort_values(col)
    if typ == "negative":
        return df[s < 0]
    if typ == "date_text":
        bad = pd.to_datetime(s, errors="coerce").isna() & s.notna()
        return df[bad] if bad.any() else df.head(5)
    return df.head(5)


def guess_key(df: pd.DataFrame) -> str | None:
    return next((c for c in df.columns if kind(df[c]) == ID), None)


# ───────────── joins ─────────────
def relation(left: pd.Series, right: pd.Series) -> str:
    lu, ru = left.dropna().is_unique, right.dropna().is_unique
    return {(True, True): "1:1", (True, False): "1:N", (False, True): "N:1", (False, False): "N:M"}[(lu, ru)]


def suggest_keys(left: pd.DataFrame, right: pd.DataFrame) -> pd.DataFrame:
    """Column pairs that could join two tables, scored by how much their values overlap.
    Candidates: same name, both ID-like, or one name inside the other (date / order_date)."""
    rows = []
    for lc in left.columns:
        for rc in right.columns:
            same = lc == rc
            idish = "id" in lc.lower() and "id" in rc.lower()
            inside = lc.lower() in rc.lower() or rc.lower() in lc.lower()
            if not (same or idish or inside):
                continue
            lv, rv = set(_as_text(left[lc]).dropna().unique()), set(_as_text(right[rc]).dropna().unique())
            if not lv or not rv:
                continue
            overlap = len(lv & rv) / min(len(lv), len(rv))
            if overlap == 0:
                continue
            rows.append({"left key": lc, "right key": rc, "overlap %": round(100 * overlap, 1),
                         "relation": relation(left[lc], right[rc]), "score": overlap + 0.2 * same})
    cols = ["left key", "right key", "overlap %", "relation", "score"]
    return pd.DataFrame(rows, columns=cols).sort_values("score", ascending=False).reset_index(drop=True)


def _as_text(s: pd.Series) -> pd.Series:
    if pt.is_datetime64_any_dtype(s):
        return s.dt.strftime("%Y-%m-%d")
    if pt.is_float_dtype(s) and (s.dropna() % 1 == 0).all():
        s = s.astype("Int64")  # 1001.0 and "1001" should match
    return s.astype("string")


def same_key_type(left: pd.Series, right: pd.Series) -> bool:
    both_num = pt.is_numeric_dtype(left) and pt.is_numeric_dtype(right)
    both_date = pt.is_datetime64_any_dtype(left) and pt.is_datetime64_any_dtype(right)
    both_text = not any(pt.is_numeric_dtype(x) or pt.is_datetime64_any_dtype(x) for x in (left, right))
    return both_num or both_date or both_text


def join(left: pd.DataFrame, right: pd.DataFrame, lk: str, rk: str, how: str) -> tuple[pd.DataFrame, dict]:
    """Merge with stats. Keys of different types (number vs text, date vs text) are compared as text."""
    cast = not same_key_type(left[lk], right[rk])
    if cast:
        left, right = left.assign(**{lk: _as_text(left[lk])}), right.assign(**{rk: _as_text(right[rk])})
    merged = left.merge(right, left_on=lk, right_on=rk, how=how, suffixes=("", "_r"), indicator=True)
    stats = {"left rows": len(left), "right rows": len(right), "result rows": len(merged),
             "unmatched left": int((merged["_merge"] == "left_only").sum()),
             "unmatched right": int((merged["_merge"] == "right_only").sum()),
             "matched": int((merged["_merge"] == "both").sum()), "relation": relation(left[lk], right[rk]), "cast": cast}
    out = merged.drop(columns="_merge")
    if lk != rk and rk in out.columns:
        out = out.drop(columns=rk)
    return out, stats


def join_chain(base: pd.DataFrame, steps: list[tuple[pd.DataFrame, str, str, str]]) -> tuple[pd.DataFrame, list[dict]]:
    """Join several tables onto a base, one after another: [(right table, left key, right key, how), ...]."""
    cur, stats = base, []
    for right, lk, rk, how in steps:
        cur, s = join(cur, right, lk, rk, how)
        stats.append(s)
    return cur, stats
