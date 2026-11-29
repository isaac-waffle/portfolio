"""Steps ①–④ — load, inspect, clean, join."""
from __future__ import annotations

import plotly.express as px
import streamlit as st

from dskit import clean, codegen, profile, samples

from . import common as C

LEFT, RIGHT = 3, 2
HOW = {"left": "LEFT (keep all left rows)", "inner": "INNER (matches only)", "outer": "FULL (keep both)", "right": "RIGHT"}


def load():
    st.header("① Load data")
    st.caption("CSV, Excel, parquet — several at once. No data handy? Use the practice set (customers, orders, daily sales).")
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        a, b = st.columns([1, 2])
        if a.button("🧪 Load practice data", type="primary", use_container_width=True):
            for n, df in samples.all_samples().items():
                C.add_raw(n, df)
            st.session_state.active = "customers"
            st.rerun()
        files = b.file_uploader("Your files", type=["csv", "tsv", "txt", "xlsx", "xls", "parquet", "json"],
                                accept_multiple_files=True, label_visibility="collapsed")
        for f in files or []:
            n = C.safe_name(f.name)
            if n not in st.session_state.raw:
                try:
                    C.add_raw(n, C.read_file(f))
                except Exception as e:  # broken file — say which one
                    st.error(f"Could not read {f.name}: {e}")
        if not C.names():
            return
        st.dataframe([{"table": n, "rows": len(C.table(n)), "columns": C.table(n).shape[1],
                       "cleaning steps": len(C.steps_of(n)), "type": "joined" if n in st.session_state.derived else "raw"}
                      for n in C.names()], hide_index=True, use_container_width=True)
        t = st.session_state.active
        st.markdown(f"**{t}** — first 10 rows")
        st.dataframe(C.table(t).head(10), use_container_width=True)
        with st.expander("✍️ Query with SQL (optionally save the result as a new table)"):
            q = st.text_area("SQL", f"SELECT * FROM {t} LIMIT 20", height=110)
            new = st.text_input("New table name (leave empty to not save)", "")
            if st.button("Run"):
                try:
                    res = C.run_sql(q)
                    st.dataframe(res, hide_index=True)
                    if new:
                        nm = C.safe_name(new)
                        C.add_derived(nm, res, f"{nm} = pd.read_sql_query('''{q}''', con)", q)
                        st.success(f"Saved as '{nm}'")
                except Exception as e:  # user-written SQL
                    st.error(f"SQL error: {e}")
    with right:
        C.code_panel("1_load", *codegen.load(list(st.session_state.raw)))


def inspect():
    t = C.need_table()
    if not t:
        return
    st.header("② Inspect · find problems")
    df = C.table(t)
    key = profile.guess_key(df)
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        C.kpis([("Rows", f"{len(df):,}"), ("Columns", str(df.shape[1])), ("Duplicate rows", f"{int(df.duplicated().sum()):,}"),
                ("Blank cells", f"{int(df.isna().sum().sum()):,}")])
        iss = profile.issues(df, key)
        st.subheader("🚩 Problems")
        if iss.empty:
            st.success("Nothing stands out")
        else:
            st.dataframe(iss, hide_index=True, use_container_width=True)
            st.caption("→ In ③ Clean, 'Add suggested steps' fixes these in one click.")
        st.subheader("Column by column")
        st.dataframe(profile.overview(df), hide_index=True, use_container_width=True)
        nums = [c for c in df.columns if profile.kind(df[c]) == profile.NUM]
        col = st.selectbox("Distribution of", nums) if nums else None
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
    return (label, f"{b:,}", f"was {a:,} ({b - a:+,})")


def tidy():
    t = C.need_table()
    if not t:
        return
    st.header("③ Clean")
    if t in st.session_state.derived:
        st.info("This is a joined table. Clean the raw tables, then join again.")
        return
    raw = st.session_state.raw[t]
    steps = C.steps_of(t)
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        a, b = st.columns(2)
        if a.button("✨ Add suggested steps", type="primary", use_container_width=True):
            sugg = clean.suggest_steps(profile.issues(raw, profile.guess_key(raw)))
            C.set_steps(t, steps + [s for s in sugg if s not in steps])
            st.rerun()
        if b.button("↺ Start over", use_container_width=True):
            C.set_steps(t, [])
            st.rerun()
        with st.form("add_step", border=False):
            c1, c2, c3 = st.columns([2, 2, 1])
            op = c1.selectbox("Action", list(clean.OPS), format_func=clean.OPS.get)
            col = c2.selectbox("Column", list(C.table(t).columns))
            if c3.form_submit_button("Add", use_container_width=True):
                C.set_steps(t, steps + [{"op": op} if op == "dedupe" else {"op": op, "col": col}])
                st.rerun()
        out, results, sql = clean.apply_steps(raw, steps, t)
        for i, (s, r) in enumerate(zip(steps, results)):
            c1, c2 = st.columns([6, 1])
            c1.markdown(f"**{i + 1}. {clean.OPS[s['op']]}** {('· `' + s['col'] + '`') if s.get('col') else ''} — {r.note}")
            if c2.button("✕", key=f"del_{t}_{i}"):
                C.set_steps(t, steps[:i] + steps[i + 1:])
                st.rerun()
        if not steps:
            st.caption("No steps yet. Add the suggestions or pick your own.")
        C.kpis([_before_after("Rows", len(raw), len(out)),
                _before_after("Blank cells", int(raw.isna().sum().sum()), int(out.isna().sum().sum())),
                _before_after("Duplicate rows", int(raw.duplicated().sum()), int(out.duplicated().sum()))])
        st.dataframe(out.head(10), use_container_width=True)
    with right:
        C.code_panel("3_clean", codegen.cleaning(t, [r.python for r in results]), sql)


def _join_warnings(s: dict, how: str):
    if s["relation"] == "N:M":
        st.error("Keys repeat on both sides (N:M) → rows multiply silently. Dedupe one side in ③ Clean first.")
    elif how == "left" and s["result rows"] > s["left rows"]:
        st.warning(f"{s['left rows']:,} left rows → {s['result rows']:,}. It's 1:N — make sure that growth is expected.")
    if s["unmatched left"] or s["unmatched right"]:
        st.caption("Unmatched keys = IDs that exist on one side only. Missing input or deleted records?")


def link():
    if len(C.names()) < 2:
        st.header("④ Join tables")
        st.info("You need at least two tables to join.")
        return
    st.header("④ Join tables on a key")
    ns = C.names()
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        c1, c2 = st.columns(2)
        lt = c1.selectbox("Left table", ns, index=0)
        rt = c2.selectbox("Right table", [n for n in ns if n != lt], index=0)
        L, R = C.table(lt), C.table(rt)
        sugg = profile.suggest_keys(L, R)
        if sugg.empty:
            st.warning("No key with matching names or values found. Pick one yourself.")
            lk0, rk0 = L.columns[0], R.columns[0]
        else:
            st.dataframe(sugg.drop(columns="score"), hide_index=True, use_container_width=True)
            lk0, rk0 = sugg.iloc[0]["left key"], sugg.iloc[0]["right key"]
        c1, c2, c3 = st.columns(3)
        lk = c1.selectbox("Left key", list(L.columns), index=list(L.columns).index(lk0))
        rk = c2.selectbox("Right key", list(R.columns), index=list(R.columns).index(rk0))
        how = c3.selectbox("How", list(HOW), format_func=HOW.get)
        try:
            merged, s = profile.join(L, R, lk, rk, how)
        except Exception as e:  # e.g. keys of different types
            st.error(f"Join failed: {e}")
            return
        C.kpis([("Relation", s["relation"]), ("Result rows", f"{s['result rows']:,}"),
                ("Unmatched left", f"{s['unmatched left']:,}"), ("Unmatched right", f"{s['unmatched right']:,}")])
        _join_warnings(s, how)
        st.dataframe(merged.head(10), use_container_width=True)
        name = st.text_input("New table name", f"{lt}_{rt}")
        py, sql = codegen.join(C.code_name(lt), C.code_name(rt), lk, rk, how, s["relation"])
        if st.button("💾 Save as new table", type="primary"):
            nm = C.safe_name(name)
            C.add_derived(nm, merged, py.replace("merged", nm), sql.split(";")[0] + ";")
            st.success(f"Saved '{nm}' — pick it in the sidebar for the next steps")
    with right:
        C.code_panel("4_join", py, sql)
