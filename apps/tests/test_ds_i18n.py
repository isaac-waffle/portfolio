"""DS Template Korean/English: every translated string has a Korean entry, and switching language works."""
import re
import sys
from pathlib import Path

import pytest

APPS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APPS))
from dskit import clean, codegen, i18n, models, profile, relate, samples  # noqa: E402

TR_CALL = re.compile(r"""\btr\(\s*((?:"[^"\n]*"\s*)+|'[^'\n]*')""")
EMOJI = re.compile(r"[\U0001F300-\U0001FAFF☀-➿①-⓿—]")


@pytest.fixture(autouse=True)
def english_after():
    yield
    i18n.set_lang("en")


def _sources():
    return [APPS / "ds_lab.py", *sorted((APPS / "dskit").glob("*.py")), *sorted((APPS / "dsui").glob("*.py"))]


def _literal_keys() -> set[str]:
    keys = set()
    for f in _sources():
        for m in TR_CALL.finditer(f.read_text()):
            g = m.group(1)
            keys.add(g[1:-1] if g.startswith("'") else "".join(re.findall(r'"([^"\n]*)"', g)))
    return keys


def _label_keys() -> set[str]:
    """Labels passed to tr() indirectly (dict values, chart names)."""
    from dsui import steps_join, steps_model
    return (set(clean.OPS.values()) | set(clean.EXPLAIN.values()) | set(relate.TASKS.values()) | set(models.TS_MODELS.values())
            | {v for d in models.TAB_MODELS.values() for v in d.values()} | set(steps_join.HOW.values())
            | set(steps_model.CHARTS) | set(steps_model.FREQ.values()) | set(profile.KINDS))


def test_every_string_has_korean():
    missing = sorted((_literal_keys() | _label_keys()) - set(i18n.KO))
    assert not missing, missing


def test_placeholders_match():
    field = re.compile(r"\{(\w+)")
    bad = [k for k, v in i18n.KO.items() if set(field.findall(k)) != set(field.findall(v))]
    assert not bad, bad


def test_no_emoji_or_em_dash_in_ui_text():
    assert not [k for k, v in i18n.KO.items() if EMOJI.search(k) or EMOJI.search(v)]


def test_switching_language():
    i18n.set_lang("ko")
    iss = profile.issues(samples.customers(), "customer_id")
    assert "완전히 같은 줄 8개" in " ".join(iss["issue"])
    assert iss["fix"].iloc[0] == "drop duplicates"  # data keys stay English, so cleaning suggestions still work
    assert clean.suggest_steps(iss)[0] == {"op": "dedupe"}
    i18n.set_lang("en")
    assert "8 exact duplicate rows" in " ".join(profile.issues(samples.customers(), "customer_id")["issue"])


def test_unknown_language_falls_back_to_english():
    i18n.set_lang("fr")
    assert i18n.get_lang() == "en" and i18n.tr("Rows") == "Rows"


def test_code_comments_translate_but_code_does_not():
    py, sql = codegen.duplicates("customers", ["a", "b"], "a")
    i18n.set_lang("ko")
    ko_py, ko_sql = i18n.code_comments(py), i18n.code_comments(sql)
    assert "완전히 같은 줄" in ko_py and "키가 겹치는 줄" in ko_sql
    strip = lambda s: [ln.split("#")[0].split("--")[0] for ln in s.splitlines()]  # noqa: E731
    assert strip(ko_py) == strip(py) and strip(ko_sql) == strip(sql)
