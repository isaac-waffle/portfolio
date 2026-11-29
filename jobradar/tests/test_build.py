"""Tests for the build step: filtering, enrichment and the output file."""
import json

from jobradar import build, enrich


def posting(**kw):
    base = {"id": "gh-a-1", "company": "Acme", "title": "Data Analyst", "city": "Amsterdam", "nl": True,
            "url": "https://x", "posted": "2026-11-20", "workplace": "",
            "text": "Python and SQL. Fluent Dutch required. " + "We build data products for millions of users. " * 4,
            "salary": None}
    return {**base, **kw}


def test_enrich_posting_shapes_job():
    lex = enrich.load_lexicon()
    co = {"name": "Acme", "ind": ["Acme B.V."]}
    job = build.enrich_posting(posting(), co, ["Acme B.V."], True, lex)
    assert job["family"] == "Analytics" and job["level"] == "Mid"
    assert job["sponsor"] == {"status": "yes", "name": "Acme B.V."}
    assert job["dutch_required"] is True
    assert job["skills"][:2] == ["Python", "SQL"]
    assert "nl" not in job


def test_salary_falls_back_to_text():
    lex = enrich.load_lexicon()
    p = posting(text="Salary € 4.200 - € 5.000 per month. Python.")
    job = build.enrich_posting(p, {"name": "Acme", "ind": []}, [], True, lex)
    assert job["salary"]["monthly_min"] == 4200
    assert job["sponsor"]["status"] == "no"


def test_select_keeps_nl_data_roles_and_dedupes():
    ps = [posting(), posting(id="gh-a-2", title="Account Manager"), posting(id="gh-a-3", nl=False),
          posting(id="gh-a-4"), posting(id="gh-a-5", title="Data Engineer", text="x")]
    kept = build.select(ps)
    assert [p["id"] for p in kept] == ["gh-a-1"]


def test_text_is_capped():
    lex = enrich.load_lexicon()
    job = build.enrich_posting(posting(text="x " * 10000), {"name": "Acme", "ind": []}, [], False, lex)
    assert len(job["text"]) <= build.TEXT_CAP + 1


def test_write_output(tmp_path):
    jobs = [{"id": "b", "posted": "2026-11-01"}, {"id": "a", "posted": "2026-11-20"}]
    path = build.write_output(tmp_path, jobs, [{"company": "Acme", "found": 2, "error": None}], True)
    data = json.loads(path.read_text())
    assert [j["id"] for j in data["jobs"]] == ["a", "b"]
    assert data["thresholds"]["under30"] == 4357
    assert data["register_loaded"] is True
    assert "generated_at" in data


def test_main_refuses_to_publish_without_register(monkeypatch, tmp_path):
    monkeypatch.setattr(build, "load_register", lambda: ([], False))
    monkeypatch.setattr(build, "collect", lambda *a: ([{"id": "a", "posted": "2026-11-20"}], []))
    assert build.main(["--out", str(tmp_path)]) == 1
    assert not (tmp_path / "jobs.json").exists()
