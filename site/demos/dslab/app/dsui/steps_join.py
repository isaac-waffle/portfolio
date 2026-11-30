"""Step 4: join several tables onto a base table, one after another, then save the result."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from dskit import codegen, profile
from dskit.i18n import tr

from . import common as C

LEFT, RIGHT = 3, 2
HOW = {"left": "LEFT (keep all left rows)", "inner": "INNER (matches only)", "outer": "FULL (keep both)", "right": "RIGHT"}


def _plan(ns: list[str]) -> dict:
    """The join plan lives in session state: {"base": name, "steps": [{"table", "lk", "rk", "how"}]}."""
    p = st.session_state.join_plan
    if not p or p["base"] not in ns:
        p = {"base": ns[0], "steps": []}
    steps = [s for s in p["steps"] if s["table"] in ns]
    return {"base": p["base"], "steps": steps}


def _set_plan(p: dict, reset: bool = False):
    st.session_state.join_plan = p
    if reset:  # rows shifted: let the widgets start again from the plan
        for k in [k for k in st.session_state if str(k).startswith("j_")]:
            del st.session_state[k]


def _guess_keys(cur: pd.DataFrame, right: pd.DataFrame) -> tuple[str, str]:
    sugg = profile.suggest_keys(cur, right)
    if sugg.empty:
        return cur.columns[0], right.columns[0]
    return sugg.iloc[0]["left key"], sugg.iloc[0]["right key"]


def _warn(s: dict, how: str):
    if s["relation"] == "N:M":
        st.error(tr("Keys repeat on both sides (N:M), so rows multiply silently. Dedupe one side in step 3 first."))
    elif how == "left" and s["result rows"] > s["left rows"]:
        st.warning(tr("{a:,} left rows became {b:,}. It's 1:N, so check that the growth is expected.",
                      a=s["left rows"], b=s["result rows"]))


def _step_row(i: int, step: dict, cur: pd.DataFrame, ns: list[str]) -> dict | None:
    """One join in the chain. Returns the edited step, or None when removed."""
    with st.container(border=True):
        c = st.columns([3, 3, 3, 3, 2], vertical_alignment="bottom")
        table = c[0].selectbox(tr("Join table"), ns, index=ns.index(step["table"]), key=f"j_t{i}")
        right = C.table(table)
        if table != step["table"]:
            lk, rk = _guess_keys(cur, right)
            step = {**step, "table": table, "lk": lk, "rk": rk}
        lcols, rcols = list(cur.columns), list(right.columns)
        lk = c[1].selectbox(tr("Left key"), lcols, index=lcols.index(step["lk"]) if step["lk"] in lcols else 0, key=f"j_l{i}")
        rk = c[2].selectbox(tr("Right key"), rcols, index=rcols.index(step["rk"]) if step["rk"] in rcols else 0, key=f"j_r{i}")
        how = c[3].selectbox(tr("How"), list(HOW), index=list(HOW).index(step["how"]), format_func=lambda h: tr(HOW[h]),
                             key=f"j_h{i}")
        if c[4].button(tr("Remove"), key=f"j_x{i}", use_container_width=True):
            return None
        return {"table": table, "lk": lk, "rk": rk, "how": how}


def link():
    st.header(tr("Join tables"))
    ns = C.names()
    if len(ns) < 2:
        st.info(tr("You need at least two tables to join."))
        return
    plan = _plan(ns)
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        st.caption(tr("Start from a base table and add as many joins as you need. Each join can use any column joined before it."))
        base = st.selectbox(tr("Base table"), ns, index=ns.index(plan["base"]))
        cur, new_steps, stats = C.table(base), [], []
        for i, step in enumerate(plan["steps"]):
            edited = _step_row(i, step, cur, ns)
            if edited is None:
                _set_plan({"base": base, "steps": plan["steps"][:i] + plan["steps"][i + 1:]}, reset=True)
                st.rerun()
            new_steps.append(edited)
            try:
                cur, s = profile.join(cur, C.table(edited["table"]), edited["lk"], edited["rk"], edited["how"])
            except Exception as e:  # anything the merge rejects; keep the page usable so the keys can be fixed
                st.error(tr("Join failed: {e}", e=e))
                break
            if s["cast"]:
                st.caption(tr("The two keys had different types, so they were compared as text."))
            st.caption(tr("{rel} · {rows:,} rows · {ul:,} unmatched left · {ur:,} unmatched right",
                          rel=s["relation"], rows=s["result rows"], ul=s["unmatched left"], ur=s["unmatched right"]))
            _warn(s, edited["how"])
            stats.append(s)
        if st.button(tr("Add a join"), use_container_width=False):
            other = next((n for n in ns if n != base and n not in [s["table"] for s in new_steps]), ns[-1])
            lk, rk = _guess_keys(cur, C.table(other))
            _set_plan({"base": base, "steps": new_steps + [{"table": other, "lk": lk, "rk": rk, "how": "left"}]}, reset=True)
            st.rerun()
        _set_plan({"base": base, "steps": new_steps})
        C.kpis([(tr("Joins"), str(len(new_steps))), (tr("Result rows"), f"{len(cur):,}"), (tr("Columns"), str(cur.shape[1]))])
        st.dataframe(cur.head(10), use_container_width=True)
        steps_code = [{**s, "table": C.code_name(s["table"]), "cols": list(C.table(s["table"]).columns)} for s in new_steps]
        py, sql = codegen.join_chain(C.code_name(base), list(C.table(base).columns), steps_code)
        if new_steps:
            name = st.text_input(tr("New table name"), "_".join([base] + [s["table"] for s in new_steps])[:60])
            if st.button(tr("Save as new table"), type="primary"):
                nm = C.safe_name(name)
                C.add_derived(nm, cur, py.replace("merged", nm), sql)
                st.success(tr("Saved '{nm}'. Pick it in the sidebar for the next steps.", nm=nm))
    with right:
        C.code_panel("4_join", py, sql)
