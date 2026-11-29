"""Browser (stlite) stand-in for apps/notebook_st.py: the portfolio site's look instead of the notebook theme."""
import streamlit as st

CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, .stApp { font-family: "Inter", -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif; }
[data-testid="stHeader"] { background: transparent; }
h1, h2 { letter-spacing: -0.01em; font-weight: 700 !important; }
[data-testid="stMetric"] { border: 1px solid rgba(128, 140, 170, .28); border-radius: 12px; padding: 10px 14px; }
[data-testid="stExpander"] details { border-radius: 12px; }
</style>"""


def apply():
    st.markdown(CSS, unsafe_allow_html=True)
