"""Copy the DS Template app into the site so it runs in the browser with stlite (site/demos/dslab.html).

  .venv/bin/python apps/ds_site_sync.py

Writes site/demos/dslab/app/ (ds_lab.py, dskit/*.py, dsui/*.py) and files.json, the list the page mounts.
The site gets site_theme.py mounted as notebook_st.py, so the browser version uses the site's look.
apps/tests/test_ds_site.py fails when the copies drift from apps/, so run this after changing the app.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

APPS = Path(__file__).resolve().parent
OUT = APPS.parent / "site" / "demos" / "dslab"
APP_OUT = OUT / "app"
PACKAGES = ("dskit", "dsui")


def sources() -> list[Path]:
    files = [APPS / "ds_lab.py"]
    for pkg in PACKAGES:
        files += sorted((APPS / pkg).glob("*.py"))
    return files


def mounts() -> dict[str, str]:
    """Path inside the browser's Python → URL relative to site/demos/."""
    out = {str(f.relative_to(APPS)): f"dslab/app/{f.relative_to(APPS)}" for f in sources()}
    return {**out, "notebook_st.py": "dslab/site_theme.py"}


def sync() -> list[Path]:
    if APP_OUT.exists():
        shutil.rmtree(APP_OUT)
    written = []
    for f in sources():
        dest = APP_OUT / f.relative_to(APPS)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, dest)
        written.append(dest)
    (OUT / "files.json").write_text(json.dumps(mounts(), indent=1) + "\n")
    return written


if __name__ == "__main__":
    for p in sync():
        print(p.relative_to(APPS.parent))
