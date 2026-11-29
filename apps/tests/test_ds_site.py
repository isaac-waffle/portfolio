"""The browser copy of DS Template (site/demos/dslab) must match apps/. Fix with: .venv/bin/python apps/ds_site_sync.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ds_site_sync as S  # noqa: E402

SITE_DEMOS = S.OUT.parent


def test_site_copies_match_apps():
    stale = [str(f.relative_to(S.APPS)) for f in S.sources()
             if not (S.APP_OUT / f.relative_to(S.APPS)).exists()
             or (S.APP_OUT / f.relative_to(S.APPS)).read_bytes() != f.read_bytes()]
    assert not stale, f"run apps/ds_site_sync.py, stale: {stale}"


def test_files_json_lists_every_mount():
    listed = json.loads((S.OUT / "files.json").read_text())
    assert listed == S.mounts()
    for url in listed.values():
        assert (SITE_DEMOS / url).exists(), url


def test_no_extra_files_in_site_copy():
    expected = {S.APP_OUT / f.relative_to(S.APPS) for f in S.sources()}
    assert set(S.APP_OUT.rglob("*.py")) == expected
