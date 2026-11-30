"""Shared screen helpers: language, table state (raw, cleaning steps, joined tables), the code panel, SQLite runner."""
from __future__ import annotations

import io
import os
import re
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from dskit import clean, i18n
from dskit.i18n import tr

NAME_RE = re.compile(r"[^0-9a-zA-Z_]")
DEFAULT_LANG = os.environ.get("DS_LANG", "ko")  # local hub: Korean; the site sets DS_LANG=en
VALUE_COLS = ("severity", "kind", "fix")  # data columns whose values are fixed labels worth translating


def init():
    defaults = {"raw": {}, "steps": {}, "derived": {}, "code": {}, "active": None, "y": None, "X": [], "task": None,
                "lang": DEFAULT_LANG, "seen_uploads": set(), "models": {}, "join_plan": None, "opened_issue": None}
    for k, v in defaults.items():
        st.session_state.setdefault(k, v)
    i18n.set_lang(st.session_state.lang)


def language_picker():
    langs = list(i18n.LANGS)
    pick = st.radio(tr("Language"), langs, index=langs.index(st.session_state.lang), format_func=i18n.LANGS.get,
                    horizontal=True, key="lang_pick")
    if pick != st.session_state.lang:
        st.session_state.lang = pick
        st.rerun()


def show(df: pd.DataFrame, hide: tuple = (), **kw):
    """st.dataframe with translated headers and label values; the data itself keeps English keys.
    Pass key=... and on_select="rerun" to make rows clickable; the selection event is returned."""
    out = df.drop(columns=[c for c in hide if c in df.columns])
    for c in VALUE_COLS:
        if c in out.columns:
            out[c] = out[c].map(lambda v: tr(v) if isinstance(v, str) else v)
    if "column" in out.columns:  # real column names stay as they are; only the "(all rows)" marker is a label
        out["column"] = out["column"].replace({"(all rows)": tr("(all rows)")})
    return st.dataframe(out.rename(columns=lambda c: tr(str(c))), hide_index=True, use_container_width=True, **kw)


def safe_name(s: str) -> str:
    n = NAME_RE.sub("_", Path(s).stem).strip("_").lower() or "table"
    return n if not n[0].isdigit() else "t_" + n


def read_file(f) -> pd.DataFrame:
    name = f.name.lower()
    data = f.getvalue()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(data))
    if name.endswith(".parquet"):
        return pd.read_parquet(io.BytesIO(data))
    if name.endswith(".json"):
        return pd.read_json(io.BytesIO(data))
    sep = "\t" if name.endswith((".tsv", ".txt")) else None
    return pd.read_csv(io.BytesIO(data), sep=sep, engine="python")


def add_raw(name: str, df: pd.DataFrame):
    ss = st.session_state
    ss.raw = {**ss.raw, name: df}
    ss.steps = {**ss.steps, name: []}
    ss.active = ss.active or name


def remove_table(name: str):
    """Forget a table (raw or joined). Tables joined from it keep their own copy."""
    ss = st.session_state
    ss.raw = {n: d for n, d in ss.raw.items() if n != name}
    ss.steps = {n: s for n, s in ss.steps.items() if n != name}
    ss.derived = {n: d for n, d in ss.derived.items() if n != name}
    if ss.active == name:
        ss.active = next(iter(names()), None)


def replace_all(state: dict):
    """Swap in a whole saved project (see dskit.project)."""
    ss = st.session_state
    for k in ("raw", "steps", "derived", "y", "X", "task", "active"):
        ss[k] = state[k]
    ss.code, ss.join_plan, ss.models = {}, None, {}


def add_derived(name: str, df: pd.DataFrame, py: str, sql: str):
    ss = st.session_state
    ss.derived = {**ss.derived, name: {"df": df, "py": py, "sql": sql}}
    ss.active = name


def names() -> list[str]:
    return list(st.session_state.raw) + list(st.session_state.derived)


def steps_of(name: str) -> list[dict]:
    return st.session_state.steps.get(name, [])


def set_steps(name: str, steps: list[dict]):
    st.session_state.steps = {**st.session_state.steps, name: list(steps)}


def code_name(name: str) -> str:
    """Name used in generated code: name_clean once it has cleaning steps."""
    return f"{name}_clean" if steps_of(name) else name


def table(name: str) -> pd.DataFrame:
    ss = st.session_state
    if name in ss.derived:
        return ss.derived[name]["df"]
    return clean.apply_steps(ss.raw[name], steps_of(name), name)[0]


def run_sql(query: str) -> pd.DataFrame:
    """Raw tables under their own name, cleaned ones as name_clean, joined tables by their name, all in SQLite."""
    con = sqlite3.connect(":memory:")
    try:
        for n, df in st.session_state.raw.items():
            df.to_sql(n, con, index=False)
            if steps_of(n):
                table(n).to_sql(f"{n}_clean", con, index=False)
        for n, d in st.session_state.derived.items():
            d["df"].to_sql(n, con, index=False)
        return pd.read_sql_query(query, con)
    finally:
        con.close()


def remember(step: str, py: str, sql: str):
    st.session_state.code = {**st.session_state.code, step: (py, sql)}


def code_panel(step: str, py: str, sql: str, runnable: bool = True):
    """Right side: Python and SQL doing exactly what the left side shows."""
    py, sql = i18n.code_comments(py), i18n.code_comments(sql)
    remember(step, py, sql)
    st.markdown(f"**{tr('Code')}**")
    tp, ts = st.tabs(["Python", "SQL"])
    with tp:
        st.code(py, language="python", line_numbers=True, wrap_lines=True)
    with ts:
        if not sql:
            st.caption(tr("Python fits this step better than SQL."))
            return
        st.code(sql, language="sql", line_numbers=True, wrap_lines=True)
        if runnable and st.button(tr("Run this SQL"), key=f"run_{step}"):
            first = sql.split(";")[0] if sql.count(";") > 1 else sql
            try:
                st.dataframe(run_sql(first.strip().rstrip(";")), height=220, hide_index=True)
                if sql.count(";") > 1:
                    st.caption(tr("Ran the first statement only."))
            except Exception as e:  # e.g. SQL edited by hand; show the reason only
                st.error(tr("SQL error: {e}", e=e))


def need_table() -> str | None:
    if not names():
        st.info(tr("Load a file or the practice data in step 1 first."))
        return None
    return st.session_state.active


def kpis(items: list[tuple]):
    """(label, value) or (label, value, small note underneath)."""
    cols = st.columns(len(items))
    for c, item in zip(cols, items):
        label, value, *delta = item
        try:
            c.metric(label, value, delta[0] if delta else None, delta_color="off", delta_arrow="off")
        except TypeError:  # older Streamlit (the browser build) has no delta_arrow
            c.metric(label, value, delta[0] if delta else None, delta_color="off")
