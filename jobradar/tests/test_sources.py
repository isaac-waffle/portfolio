"""Tests for turning each ATS payload into the common posting shape (no network)."""
from jobradar import sources

CO = {"name": "Acme", "ats": "greenhouse", "token": "acme"}


def test_greenhouse_normalize_nl_job():
    raw = {
        "id": 7, "title": "Data Analyst", "absolute_url": "https://x/7",
        "location": {"name": "Amsterdam"}, "offices": [],
        "first_published": "2026-11-01T10:00:00-05:00", "updated_at": "2026-11-20T08:00:00-05:00",
        "content": "&lt;p&gt;Use SQL&lt;/p&gt;",
    }
    p = sources.normalize_greenhouse(raw, CO)
    assert p["id"] == "greenhouse-acme-7"
    assert p["city"] == "Amsterdam" and p["nl"] is True
    assert p["text"] == "Use SQL"
    assert p["posted"] == "2026-11-01"
    assert p["salary"] is None


def test_greenhouse_office_location_counts():
    raw = {"id": 8, "title": "Data Engineer", "absolute_url": "u", "location": {"name": "Hybrid"},
           "offices": [{"name": "Amsterdam HQ", "location": "Amsterdam, Netherlands"}], "content": ""}
    p = sources.normalize_greenhouse(raw, CO)
    assert p["nl"] is True and p["city"] == "Amsterdam"


def test_greenhouse_foreign_job():
    raw = {"id": 9, "title": "Data Analyst", "absolute_url": "u", "location": {"name": "Berlin"}, "offices": [], "content": ""}
    assert sources.normalize_greenhouse(raw, CO)["nl"] is False


def test_ashby_normalize_with_compensation_and_secondary_location():
    raw = {
        "id": "abc", "title": "Senior Data Scientist", "jobUrl": "https://j/abc",
        "location": "London", "secondaryLocations": [{"location": "Amsterdam"}],
        "workplaceType": "Hybrid", "publishedAt": "2026-10-21T08:17:48.381+00:00",
        "descriptionPlain": "Python and stats",
        "compensation": {"summaryComponents": [{"compensationType": "Salary", "interval": "1 YEAR",
                                                "currencyCode": "EUR", "minValue": 70000, "maxValue": 90000}]},
    }
    p = sources.normalize_ashby(raw, {"name": "Mollie", "ats": "ashby", "token": "mollie"})
    assert p["nl"] is True and p["city"] == "Amsterdam" and p["workplace"] == "Hybrid"
    assert p["salary"]["min"] == 70000 and p["salary"]["period"] == "year"


def test_ashby_ignores_non_eur_compensation():
    raw = {"id": "x", "title": "Data Analyst", "jobUrl": "u", "location": "Amsterdam", "descriptionPlain": "",
           "compensation": {"summaryComponents": [{"compensationType": "Salary", "interval": "1 YEAR",
                                                   "currencyCode": "GBP", "minValue": 1, "maxValue": 2}]}}
    assert sources.normalize_ashby(raw, CO)["salary"] is None


def test_recruitee_normalize():
    raw = {"id": 5, "title": "Data Engineer", "careers_url": "https://c/5", "city": "Amsterdam", "country_code": "NL",
           "published_at": "2026-11-24 10:10:44 UTC", "description": "<p>dbt</p>", "requirements": "<ul><li>SQL</li></ul>",
           "salary": {"min": "4500", "max": "6000", "period": "month", "currency": "EUR"}, "hybrid": True, "remote": False}
    p = sources.normalize_recruitee(raw, {"name": "bunq", "ats": "recruitee", "token": "bunq"})
    assert p["nl"] is True and p["posted"] == "2026-11-24"
    assert "dbt" in p["text"] and "• SQL" in p["text"]
    assert p["salary"]["monthly_min"] == 4500
    assert p["workplace"] == "Hybrid"


def test_smartrecruiters_normalize_detail():
    raw = {"id": "1", "name": "BI Analyst", "location": {"city": "Rotterdam", "country": "nl", "remote": False},
           "releasedDate": "2026-11-19T14:12:01.001Z", "postingUrl": "https://sr/1",
           "jobAd": {"sections": {"jobDescription": {"text": "<p>Tableau</p>"}, "qualifications": {"text": "<p>SQL</p>"}}}}
    p = sources.normalize_smartrecruiters(raw, {"name": "Coolblue", "ats": "smartrecruiters", "token": "Coolblue"})
    assert p["nl"] is True and p["city"] == "Rotterdam"
    assert "Tableau" in p["text"] and "SQL" in p["text"]


def test_find_nl_city():
    assert sources.find_nl_city("Utrecht, Netherlands") == "Utrecht"
    assert sources.find_nl_city("Den Haag") == "The Hague"
    assert sources.find_nl_city("Remote - Netherlands") == "Netherlands"
    assert sources.find_nl_city("Amsterdamsestraatweg, Paris") is None
    assert sources.find_nl_city("") is None


def test_non_https_urls_are_dropped():
    raw = {"id": 1, "title": "Data Analyst", "absolute_url": "javascript:alert(1)", "location": {"name": "Amsterdam"}, "content": ""}
    assert sources.normalize_greenhouse(raw, CO)["url"] == ""
    raw2 = {**raw, "absolute_url": "https://ok/1"}
    assert sources.normalize_greenhouse(raw2, CO)["url"] == "https://ok/1"
