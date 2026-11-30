"""Sidebar panel: save the whole analysis (tables, cleaning steps, joins, X/Y) and open it again.

Locally it also keeps saved projects in apps/journal/dslab/. In the browser build (stlite) only download/upload.
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

from dskit import project
from dskit.i18n import tr

from . import common as C

IN_BROWSER = sys.platform == "emscripten"
FOLDER = Path(__file__).resolve().parents[1] / "journal" / "dslab"


def _bytes() -> bytes:
    ss = st.session_state
    return project.dump(ss.raw, ss.steps, ss.derived, {k: ss[k] for k in project.STATE_KEYS})


def _open(data: bytes, label: str):
    try:
        C.replace_all(project.load(data))
    except (ValueError, KeyError, OSError) as e:  # bad or foreign file: say why, keep the current work
        st.error(tr("Could not open {name}: {e}", name=label, e=e))
        return
    st.session_state.project_name = Path(label).stem
    st.rerun()


def _local_files():
    files = sorted(FOLDER.glob("*.dsproj"), key=lambda p: p.stat().st_mtime, reverse=True) if FOLDER.exists() else []
    if not files:
        return
    st.caption(tr("Saved on this computer"))
    for f in files[:12]:
        c1, c2, c3 = st.columns([4, 2, 2], vertical_alignment="center")
        c1.write(f.stem)
        if c2.button(tr("Open"), key=f"open_{f.stem}"):
            _open(f.read_bytes(), f.name)
        if c3.button(tr("Delete"), key=f"delp_{f.stem}"):
            f.unlink(missing_ok=True)
            st.rerun()


def _upload():
    up = st.file_uploader(tr("Open a .dsproj file"), type=["dsproj", "zip"], key="proj_upload")
    if up and up.file_id != st.session_state.get("proj_upload_seen"):
        st.session_state.proj_upload_seen = up.file_id
        _open(up.getvalue(), up.name)


def panel():
    ss = st.session_state
    with st.popover(tr("Save / open"), use_container_width=True):
        name = C.safe_name(st.text_input(tr("Project name"), ss.get("project_name", "analysis")))
        if C.names():
            if not IN_BROWSER and st.button(tr("Save on this computer"), type="primary", use_container_width=True):
                FOLDER.mkdir(parents=True, exist_ok=True)
                (FOLDER / f"{name}.dsproj").write_bytes(_bytes())
                ss.project_name = name
                st.success(tr("Saved '{nm}'", nm=name))
            st.download_button(tr("Download .dsproj"), _bytes, f"{name}.dsproj", "application/zip",
                               use_container_width=True)
        if not IN_BROWSER:
            _local_files()
        _upload()
