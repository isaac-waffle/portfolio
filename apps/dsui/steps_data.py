"""Steps 1 to 4: load, inspect, clean, join."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dskit import clean, codegen, profile, samples
from dskit.i18n import tr

from . import common as C

LEFT, RIGHT = 3, 2
HOW = {"left": "LEFT (keep all left rows)", "inner": "INNER (matches only)", "outer": "FULL (keep both)", "right": "RIGHT"}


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
        files = b.file_uploader(tr("Your files"), type=["csv", "tsv", "txt", "xlsx", "xls", "parquet", "json"],
                                accept_multiple_files=True, label_visibility="collapsed")
        for f in files or []:
            n = C.safe_name(f.name)
            if n not in st.session_state.raw:
                try:
                    C.add_raw(n, C.read_file(f))
                except Exception as e:  # broken file; say which one
                    st.error(tr("Could not read {name}: {e}", name=f.name, e=e))
        if not C.names():
            return
        rows = [{"table": n, "rows": len(C.table(n)), "columns": C.table(n).shape[1], "cleaning steps": len(C.steps_of(n)),
                 "type": tr("joined") if n in st.session_state.derived else tr("raw")} for n in C.names()]
        C.show(pd.DataFrame(rows))
        t = st.session_state.active
        st.markdown(tr("**{t}**, first 10 rows", t=t))
        st.dataframe(C.table(t).head(10), use_container_width=True)
        _sql_box(t)
    with right:
        C.code_panel("1_load", *codegen.load(list(st.session_state.raw)))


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
            C.show(iss)
            st.caption(tr("Step 3 can fix these in one click with 'Add suggested steps'."))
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


def _before_after(label: str, a: int, b: int) -> tuple:
    return (label, f"{b:,}", tr("was {a:,} ({d:+,})", a=a, d=b - a))


def _step_list(t: str, steps: list[dict], results: list):
    for i, (s, r) in enumerate(zip(steps, results)):
        c1, c2 = st.columns([6, 1])
        col = f" · `{s['col']}`" if s.get("col") else ""
        c1.markdown(f"**{i + 1}. {tr(clean.OPS[s['op']])}**{col}: {r.note}")
        if c2.button(tr("Remove"), key=f"del_{t}_{i}"):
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
        _step_list(t, steps, results)
        C.kpis([_before_after(tr("Rows"), len(raw), len(out)),
                _before_after(tr("Blank cells"), int(raw.isna().sum().sum()), int(out.isna().sum().sum())),
                _before_after(tr("Duplicate rows"), int(raw.duplicated().sum()), int(out.duplicated().sum()))])
        st.dataframe(out.head(10), use_container_width=True)
    with right:
        C.code_panel("3_clean", codegen.cleaning(t, [r.python for r in results]), sql)


def _join_warnings(s: dict, how: str):
    if s["relation"] == "N:M":
        st.error(tr("Keys repeat on both sides (N:M), so rows multiply silently. Dedupe one side in step 3 first."))
    elif how == "left" and s["result rows"] > s["left rows"]:
        st.warning(tr("{a:,} left rows became {b:,}. It's 1:N, so check that the growth is expected.",
                      a=s["left rows"], b=s["result rows"]))
    if s["unmatched left"] or s["unmatched right"]:
        st.caption(tr("Unmatched keys = IDs that exist on one side only. Missing input or deleted records?"))


def link():
    st.header(tr("Join tables"))
    if len(C.names()) < 2:
        st.info(tr("You need at least two tables to join."))
        return
    ns = C.names()
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        c1, c2 = st.columns(2)
        lt = c1.selectbox(tr("Left table"), ns, index=0)
        rt = c2.selectbox(tr("Right table"), [n for n in ns if n != lt], index=0)
        L, R = C.table(lt), C.table(rt)
        sugg = profile.suggest_keys(L, R)
        if sugg.empty:
            st.warning(tr("No key with matching names or values found. Pick one yourself."))
            lk0, rk0 = L.columns[0], R.columns[0]
        else:
            C.show(sugg.drop(columns="score"))
            lk0, rk0 = sugg.iloc[0]["left key"], sugg.iloc[0]["right key"]
        c1, c2, c3 = st.columns(3)
        lk = c1.selectbox(tr("Left key"), list(L.columns), index=list(L.columns).index(lk0))
        rk = c2.selectbox(tr("Right key"), list(R.columns), index=list(R.columns).index(rk0))
        how = c3.selectbox(tr("How"), list(HOW), format_func=lambda h: tr(HOW[h]))
        try:
            merged, s = profile.join(L, R, lk, rk, how)
        except Exception as e:  # e.g. keys of different types
            st.error(tr("Join failed: {e}", e=e))
            return
        C.kpis([(tr("Relation"), s["relation"]), (tr("Result rows"), f"{s['result rows']:,}"),
                (tr("Unmatched left"), f"{s['unmatched left']:,}"), (tr("Unmatched right"), f"{s['unmatched right']:,}")])
        _join_warnings(s, how)
        st.dataframe(merged.head(10), use_container_width=True)
        name = st.text_input(tr("New table name"), f"{lt}_{rt}")
        py, sql = codegen.join(C.code_name(lt), C.code_name(rt), lk, rk, how, s["relation"])
        if st.button(tr("Save as new table"), type="primary"):
            nm = C.safe_name(name)
            C.add_derived(nm, merged, py.replace("merged", nm), sql.split(";")[0] + ";")
            st.success(tr("Saved '{nm}'. Pick it in the sidebar for the next steps.", nm=nm))
    with right:
        C.code_panel("4_join", py, sql)
