"""Data-analysis template — the analysis routine you repeat every time, on one screen.

Load → inspect → clean → join → visualize → X/Y and relations → light models → export code.
Each step shows results on the left and the matching Python and SQL on the right (with your table and column names).

  .venv/bin/streamlit run apps/ds_lab.py --server.port 8506
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

import notebook_st  # noqa: E402
from dsui import common as C  # noqa: E402
from dsui import steps_data as D  # noqa: E402
from dsui import steps_model as M  # noqa: E402

STEPS = {
    "① Load": D.load,
    "② Inspect": D.inspect,
    "③ Clean": D.tidy,
    "④ Join": D.link,
    "⑤ Visualize": M.visualize,
    "⑥ X · Y · relations": M.relations,
    "⑦ Model": M.model,
    "⑧ Export code": M.export,
}

st.set_page_config(page_title="DS Template", page_icon="🔬", layout="wide")
notebook_st.apply()
C.init()

with st.sidebar:
    st.title("DS Template")
    step = st.radio("Step", list(STEPS), label_visibility="collapsed")
    ns = C.names()
    if ns:
        st.divider()
        ss = st.session_state
        ss.active = st.selectbox("Working table", ns, index=ns.index(ss.active) if ss.active in ns else 0)
        df = C.table(ss.active)
        st.caption(f"{len(df):,} rows · {df.shape[1]} columns · {len(C.steps_of(ss.active))} cleaning steps")
        if ss.y:
            st.caption(f"Y = {ss.y} · {len(ss.X)} Xs")

STEPS[step]()
