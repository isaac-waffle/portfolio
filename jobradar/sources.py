"""Public job-board APIs (Greenhouse, Ashby, Recruitee, SmartRecruiters) mapped to one posting shape.

Posting: {id, company, title, city, nl, url, posted, workplace, text, salary}
The normalize_* functions are pure; fetch_company() is the only part that touches the network.
"""
from __future__ import annotations

import json
import logging
import re
import time
import urllib.parse
import urllib.request
from typing import Callable

from jobradar.enrich import html_to_text, salary_from_range

log = logging.getLogger("jobradar")
USER_AGENT = "portfolio-job-radar/1.0 (+https://github.com/isaac-waffle/portfolio)"

_CITIES = {
    "amsterdam": "Amsterdam", "rotterdam": "Rotterdam", "utrecht": "Utrecht", "the hague": "The Hague",
    "den haag": "The Hague", "'s-gravenhage": "The Hague", "eindhoven": "Eindhoven", "delft": "Delft",
    "leiden": "Leiden", "haarlem": "Haarlem", "groningen": "Groningen", "amstelveen": "Amstelveen",
    "hoofddorp": "Hoofddorp", "schiphol": "Schiphol", "nijmegen": "Nijmegen", "tilburg": "Tilburg",
    "breda": "Breda", "arnhem": "Arnhem", "zwolle": "Zwolle", "enschede": "Enschede", "maastricht": "Maastricht",
    "hilversum": "Hilversum", "almere": "Almere", "'s-hertogenbosch": "'s-Hertogenbosch", "den bosch": "'s-Hertogenbosch",
    "diemen": "Diemen", "capelle aan den ijssel": "Capelle aan den IJssel", "veenendaal": "Veenendaal",
    "amersfoort": "Amersfoort", "zaandam": "Zaandam", "rijswijk": "Rijswijk", "zeist": "Zeist",
}
_CITY_RX = re.compile(r"(?<![\w'])(" + "|".join(re.escape(c) for c in sorted(_CITIES, key=len, reverse=True)) + r")(?![\w])", re.I)
_COUNTRY_RX = re.compile(r"netherlands|nederland|holland", re.I)


def find_nl_city(location: str | None) -> str | None:
    """Dutch city named in a location string, 'Netherlands' for a country-only match, else None."""
    if not location:
        return None
    m = _CITY_RX.search(location)
    if m:
        return _CITIES[m.group(1).lower()]
    if _COUNTRY_RX.search(location) or re.search(r"\bNL\b", location):
        return "Netherlands"
    return None


def _first_city(*locations: str | None) -> str | None:
    found = [c for c in (find_nl_city(loc) for loc in locations) if c]
    return next((c for c in found if c != "Netherlands"), found[0] if found else None)


def _day(value) -> str:
    return str(value or "")[:10]


def _posting(company: dict, pid: str, title: str, city: str | None, url: str, posted, workplace: str,
             text: str, salary: dict | None) -> dict:
    return {"id": f"{company['ats']}-{company['token']}-{pid}".lower(), "company": company["name"],
            "title": (title or "").strip(), "city": city or "", "nl": city is not None,
            "url": url if str(url or "").startswith("https://") else "",
            "posted": _day(posted), "workplace": workplace, "text": text, "salary": salary}


# ---------- normalizers ----------

def normalize_greenhouse(raw: dict, company: dict) -> dict:
    # location.name is the posting's real place; offices list every office the board has, so only use it
    # when the location is a placeholder such as "Hybrid" or "Remote".
    loc = (raw.get("location") or {}).get("name") or ""
    offices = [o.get("location") or o.get("name") for o in raw.get("offices") or []]
    generic = re.fullmatch(r"\s*(?:hybrid|remote|flexible|multiple locations?|various)?\s*", loc, re.I)
    city = _first_city(loc, *offices) if generic else find_nl_city(loc)
    return _posting(company, str(raw.get("id")), raw.get("title"), city, raw.get("absolute_url"),
                    raw.get("first_published") or raw.get("updated_at"), "", html_to_text(raw.get("content")), None)


def _ashby_salary(raw: dict) -> dict | None:
    comps = ((raw.get("compensation") or {}).get("summaryComponents")) or []
    for c in comps:
        if c.get("compensationType") == "Salary" and c.get("currencyCode") == "EUR":
            return salary_from_range(c.get("minValue"), c.get("maxValue"), c.get("interval") or "1 YEAR")
    return None


def normalize_ashby(raw: dict, company: dict) -> dict:
    secondary = [s.get("location") for s in raw.get("secondaryLocations") or []]
    country = (((raw.get("address") or {}).get("postalAddress")) or {}).get("addressCountry")
    city = _first_city(raw.get("location"), *secondary, country)
    text = raw.get("descriptionPlain") or html_to_text(raw.get("descriptionHtml"))
    return _posting(company, str(raw.get("id")), raw.get("title"), city, raw.get("jobUrl"), raw.get("publishedAt"),
                    raw.get("workplaceType") or "", text, _ashby_salary(raw))


def normalize_recruitee(raw: dict, company: dict) -> dict:
    locs = raw.get("locations") or []
    nl = raw.get("country_code") == "NL" or any(loc.get("country_code") == "NL" for loc in locs)
    city = None
    if nl:
        names = [raw.get("city")] + [loc.get("city") or loc.get("name") for loc in locs if loc.get("country_code") == "NL"]
        city = _first_city(*names) or next((n for n in names if n), "Netherlands")
    workplace = "Remote" if raw.get("remote") else "Hybrid" if raw.get("hybrid") else "On-site"
    text = "\n\n".join(t for t in (html_to_text(raw.get("description")), html_to_text(raw.get("requirements"))) if t)
    sal = raw.get("salary") or {}
    salary = salary_from_range(sal.get("min"), sal.get("max"), sal.get("period") or "month") if sal.get("currency") in (None, "EUR") else None
    return _posting(company, str(raw.get("id")), raw.get("title"), city, raw.get("careers_url"), raw.get("published_at"),
                    workplace, text, salary)


def normalize_smartrecruiters(raw: dict, company: dict) -> dict:
    loc = raw.get("location") or {}
    city = (find_nl_city(loc.get("city")) or loc.get("city") or "Netherlands") if str(loc.get("country", "")).lower() == "nl" else None
    sections = ((raw.get("jobAd") or {}).get("sections")) or {}
    order = ("companyDescription", "jobDescription", "qualifications", "additionalInformation")
    text = "\n\n".join(t for t in (html_to_text((sections.get(k) or {}).get("text")) for k in order) if t)
    workplace = "Remote" if loc.get("remote") else "Hybrid" if loc.get("hybrid") else ""
    return _posting(company, str(raw.get("id")), raw.get("name"), city, raw.get("postingUrl"), raw.get("releasedDate"),
                    workplace, text, None)


# ---------- network ----------

def fetch_json(url: str, retries: int = 2, timeout: int = 30):
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp)
        except Exception as exc:  # noqa: BLE001 - network errors of any kind are retried, then raised
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"GET {url} failed: {last}")


def _smartrecruiters(token: str, want: Callable[[str], bool]) -> list[dict]:
    base = f"https://api.smartrecruiters.com/v1/companies/{urllib.parse.quote(token)}/postings"
    out, offset = [], 0
    while True:
        page = fetch_json(f"{base}?country=nl&limit=100&offset={offset}")
        items = page.get("content") or []
        out += [fetch_json(f"{base}/{it['id']}") for it in items if want(it.get("name", ""))]
        offset += len(items)
        if not items or offset >= page.get("totalFound", 0):
            return out


def fetch_company(company: dict, want: Callable[[str], bool]) -> list[dict]:
    """All postings for one configured company, already normalized and filtered by title."""
    ats, token = company["ats"], urllib.parse.quote(company["token"])
    if ats == "greenhouse":
        raws = fetch_json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true").get("jobs", [])
        norm = normalize_greenhouse
    elif ats == "ashby":
        raws = fetch_json(f"https://api.ashbyhq.com/posting-api/job-board/{token}?includeCompensation=true").get("jobs", [])
        norm = normalize_ashby
    elif ats == "recruitee":
        raws = fetch_json(f"https://{token}.recruitee.com/api/offers/").get("offers", [])
        norm = normalize_recruitee
    elif ats == "smartrecruiters":
        raws, norm = _smartrecruiters(company["token"], want), normalize_smartrecruiters
    else:
        raise ValueError(f"unknown ATS {ats!r} for {company['name']}")
    title_key = "name" if ats == "smartrecruiters" else "title"
    return [norm(r, company) for r in raws if want(r.get(title_key, ""))]
