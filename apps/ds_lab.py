"""Data-analysis template: the analysis routine you repeat every time, on one screen.

Load, inspect, clean, join, visualize, X/Y and relations, light models, validation, export code.
Each step shows results on the left and the matching Python and SQL on the right (with your table and column names).
Korean by default (DS_LANG=en for English); the sidebar switches language.

  .venv/bin/streamlit run apps/ds_lab.py --server.port 8506
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

import notebook_st  # noqa: E402
from dskit.i18n import tr  # noqa: E402
from dsui import common as C  # noqa: E402
from dsui import project_ui as P  # noqa: E402
from dsui import steps_data as D  # noqa: E402
from dsui import steps_join as J  # noqa: E402
from dsui import steps_model as M  # noqa: E402
from dsui import steps_validate as V  # noqa: E402

STEPS = {
    "1. Load": D.load,
    "2. Inspect": D.inspect,
    "3. Clean": D.tidy,
    "4. Join": J.link,
    "5. Visualize": M.visualize,
    "6. X and Y": M.relations,
    "7. Model": M.model,
    "8. Validation": V.validation,
    "9. Export code": M.export,
}

C.init()  # reads the language before anything is drawn
st.set_page_config(page_title=tr("DS Template"), layout="wide")
notebook_st.apply()

with st.sidebar:
    st.title(tr("DS Template"))
    step = st.radio("Step", list(STEPS), format_func=tr, label_visibility="collapsed", key="step")
    ns = C.names()
    if ns:
        st.divider()
        ss = st.session_state
        ss.active = st.selectbox(tr("Working table"), ns, index=ns.index(ss.active) if ss.active in ns else 0)
        df = C.table(ss.active)
        st.caption(tr("{rows:,} rows · {cols} columns · {steps} cleaning steps",
                      rows=len(df), cols=df.shape[1], steps=len(C.steps_of(ss.active))))
        if ss.y:
            st.caption(tr("Y = {y} · {n} Xs", y=ss.y, n=len(ss.X)))
    st.divider()
    P.panel()
    C.language_picker()

STEPS[step]()
