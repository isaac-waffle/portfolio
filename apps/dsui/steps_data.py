"""Steps 1 to 3: load, inspect, clean."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dskit import clean, codegen, i18n, profile, samples
from dskit.i18n import tr

from . import common as C

LEFT, RIGHT = 3, 2


# ───────────── 1. load ─────────────
def _sql_box(t: str):
    with st.expander(tr("Query with SQL (optionally save the result as a new table)")):
        q = st.text_area("SQL", f"SELECT * FROM {t} LIMIT 20", height=110)
        new = st.text_input(tr("New table name (leave empty to not save)"), "")
        if not st.button(tr("Run")):
            return
        try:
            res = C.run_sql(q)
            st.dataframe(res, hide_index=True)
            if new:
                nm = C.safe_name(new)
                C.add_derived(nm, res, f"{nm} = pd.read_sql_query('''{q}''', con)", q)
                st.success(tr("Saved as '{nm}'", nm=nm))
        except Exception as e:  # user-written SQL
            st.error(tr("SQL error: {e}", e=e))


def _take_uploads(files):
    """Add each uploaded file once; a table removed later is not re-added while the file stays in the uploader."""
    ss = st.session_state
    for f in files or []:
        if f.file_id in ss.seen_uploads:
            continue
        ss.seen_uploads = ss.seen_uploads | {f.file_id}
        try:
            C.add_raw(C.safe_name(f.name), C.read_file(f))
        except Exception as e:  # broken file; say which one
            st.error(tr("Could not read {name}: {e}", name=f.name, e=e))


def _table_list():
    head = st.columns([3, 2, 2, 2, 2, 2])
    for c, label in zip(head, ["table", "rows", "columns", "cleaning steps", "type", ""]):
        c.caption(tr(label) if label else "")
    for n in C.names():
        df = C.table(n)
        c = st.columns([3, 2, 2, 2, 2, 2], vertical_alignment="center")
        c[0].markdown(f"**{n}**")
        c[1].write(f"{len(df):,}")
        c[2].write(str(df.shape[1]))
        c[3].write(str(len(C.steps_of(n))))
        c[4].write(tr("joined") if n in st.session_state.derived else tr("raw"))
        if c[5].button(tr("Remove"), key=f"rm_{n}"):
            C.remove_table(n)
            st.rerun()


def load():
    st.header(tr("Load data"))
    st.caption(tr("CSV, Excel or parquet, several at once. No data handy? Use the practice set (customers, orders, daily sales)."))
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        a, b = st.columns([1, 2])
        if a.button(tr("Load practice data"), type="primary", use_container_width=True):
            for n, df in samples.all_samples().items():
                C.add_raw(n, df)
            st.session_state.active = "customers"
            st.rerun()
        _take_uploads(b.file_uploader(tr("Your files"), type=["csv", "tsv", "txt", "xlsx", "xls", "parquet", "json"],
                                      accept_multiple_files=True, label_visibility="collapsed"))
        if not C.names():
            return
        _table_list()
        t = st.session_state.active
        st.markdown(tr("**{t}**, first 10 rows", t=t))
        st.dataframe(C.table(t).head(10), use_container_width=True)
        _sql_box(t)
    with right:
        C.code_panel("1_load", *codegen.load(list(st.session_state.raw)))


# ───────────── 2. inspect ─────────────
def _code_tabs(py: str, sql: str):
    tp, ts = st.tabs(["Python", "SQL"])
    tp.code(i18n.code_comments(py), language="python", wrap_lines=True)
    ts.code(i18n.code_comments(sql), language="sql", wrap_lines=True)


def _issue_body(t: str, df: pd.DataFrame, row: dict):
    st.subheader(row["issue"])
    st.caption(f"{tr(row['severity'])} · {row['column'] if row['column'] != '(all rows)' else tr('(all rows)')}")
    col = row["column"] if row["column"] != "(all rows)" else None
    rows = profile.affected_rows(df, row["type"], col)
    st.markdown(f"**{tr('Examples')}** ({tr('{n} rows', n=len(rows))})")
    st.dataframe(rows.head(20), use_container_width=True)
    st.markdown(f"**{tr('How it was found')}**")
    _code_tabs(*codegen.detect(t, row["type"], col or "", list(df.columns)))
    st.markdown(f"**{tr('How to fix it')}**: {tr(row['fix'])}")
    step = clean.step_for_fix(row["fix"], col or "")
    if step:
        r = clean.apply_step(df, step)
        st.caption(f"{tr(clean.EXPLAIN[step['op']])} {r.note}")
        _code_tabs(f"df = {t}.copy()\n{r.python}", r.sql.replace("FROM prev", f"FROM {t}") + ";")
    else:
        st.caption(tr("Look at it before changing anything: a histogram shows whether these are separate groups."))
        _code_tabs(*codegen.chart(t, "Histogram", col, None, None))


def inspect():
    t = C.need_table()
    if not t:
        return
    st.header(tr("Inspect"))
    df = C.table(t)
    key = profile.guess_key(df)
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        C.kpis([(tr("Rows"), f"{len(df):,}"), (tr("Columns"), str(df.shape[1])),
                (tr("Duplicate rows"), f"{int(df.duplicated().sum()):,}"), (tr("Blank cells"), f"{int(df.isna().sum().sum()):,}")])
        iss = profile.issues(df, key)
        st.subheader(tr("Problems"))
        if iss.empty:
            st.success(tr("Nothing stands out"))
        else:
            st.caption(tr("Click a row to see examples, the code that found it and the code that fixes it."))
            ev = C.show(iss, hide=("type",), key=f"iss_{t}", on_select="rerun", selection_mode="single-row")
            picked = ev.selection.rows if ev else []
            sig = (t, picked[0]) if picked else None
            if sig and sig != st.session_state.opened_issue:
                st.session_state.opened_issue = sig
                st.dialog(tr("Problem details"), width="large")(_issue_body)(t, df, iss.iloc[picked[0]].to_dict())
            elif not sig:
                st.session_state.opened_issue = None
        st.subheader(tr("Column by column"))
        C.show(profile.overview(df))
        nums = [c for c in df.columns if profile.kind(df[c]) == profile.NUM]
        col = st.selectbox(tr("Distribution of"), nums) if nums else None
        if col:
            st.plotly_chart(px.box(df, x=col, points="outliers", height=200), use_container_width=True)
    with right:
        py1, sql1 = codegen.overview(t, list(df.columns))
        py2, sql2 = codegen.duplicates(t, list(df.columns), key)
        py, sql = py1 + "\n\n" + py2, sql1 + "\n\n" + sql2
        if col:
            py3, sql3 = codegen.outliers(t, col)
            py, sql = py + "\n\n# outliers (IQR)\n" + py3, sql + "\n\n-- outliers (IQR)\n" + sql3
        C.code_panel("2_inspect", py, sql)


# ───────────── 3. clean ─────────────
def _before_after(label: str, a: int, b: int) -> tuple:
    return (label, f"{b:,}", tr("was {a:,} ({d:+,})", a=a, d=b - a))


def _step_detail(t: str, before: pd.DataFrame, step: dict, r):
    st.caption(tr(clean.EXPLAIN[step["op"]]))
    ch = clean.changed_rows(before, r.df, step)
    if len(ch):
        st.markdown(f"**{tr('Rows it changed')}**")
        ch = ch.rename(columns=lambda c: c.replace("(before)", tr("(before)")).replace("(after)", tr("(after)")))
        st.dataframe(ch, use_container_width=True)
    _code_tabs(r.python, r.sql.replace("FROM prev", f"FROM {t}") + ";")


def _step_list(t: str, raw: pd.DataFrame, steps: list[dict], results: list):
    befores = [raw] + [r.df for r in results[:-1]]
    for i, (s, r, before) in enumerate(zip(steps, results, befores)):
        c1, c2, c3 = st.columns([6, 2, 2], vertical_alignment="center")
        col = f" · `{s['col']}`" if s.get("col") else ""
        c1.markdown(f"**{i + 1}. {tr(clean.OPS[s['op']])}**{col}: {r.note}")
        with c2.popover(tr("Explain"), use_container_width=True):
            _step_detail(t, before, s, r)
        if c3.button(tr("Remove"), key=f"del_{t}_{i}", use_container_width=True):
            C.set_steps(t, steps[:i] + steps[i + 1:])
            st.rerun()
    if not steps:
        st.caption(tr("No steps yet. Add the suggestions or pick your own."))


def tidy():
    t = C.need_table()
    if not t:
        return
    st.header(tr("Clean"))
    if t in st.session_state.derived:
        st.info(tr("This is a joined table. Clean the raw tables, then join again."))
        return
    raw = st.session_state.raw[t]
    steps = C.steps_of(t)
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        a, b = st.columns(2)
        if a.button(tr("Add suggested steps"), type="primary", use_container_width=True):
            sugg = clean.suggest_steps(profile.issues(raw, profile.guess_key(raw)))
            C.set_steps(t, steps + [s for s in sugg if s not in steps])
            st.rerun()
        if b.button(tr("Start over"), use_container_width=True):
            C.set_steps(t, [])
            st.rerun()
        with st.form("add_step", border=False):
            c1, c2, c3 = st.columns([2, 2, 1])
            op = c1.selectbox(tr("Action"), list(clean.OPS), format_func=lambda o: tr(clean.OPS[o]))
            col = c2.selectbox(tr("Column"), list(C.table(t).columns))
            if c3.form_submit_button(tr("Add"), use_container_width=True):
                C.set_steps(t, steps + [{"op": op} if op == "dedupe" else {"op": op, "col": col}])
                st.rerun()
        out, results, sql = clean.apply_steps(raw, steps, t)
        _step_list(t, raw, steps, results)
        C.kpis([_before_after(tr("Rows"), len(raw), len(out)),
                _before_after(tr("Blank cells"), int(raw.isna().sum().sum()), int(out.isna().sum().sum())),
                _before_after(tr("Duplicate rows"), int(raw.duplicated().sum()), int(out.duplicated().sum()))])
        st.dataframe(out.head(10), use_container_width=True)
    with right:
        C.code_panel("3_clean", codegen.cleaning(t, [r.python for r in results]), sql)
