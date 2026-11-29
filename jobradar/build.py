"""Build jobs.json: Dutch data roles from public job boards, checked against the IND sponsor register.

    python -m jobradar.build --out out

Exits non-zero (and writes nothing) when no jobs were found, so a broken run never replaces the last good file.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from jobradar import enrich, sources, sponsors

log = logging.getLogger("jobradar")
COMPANIES_PATH = Path(__file__).resolve().parent / "companies.json"
TEXT_CAP = 7000
MIN_TEXT = 150  # postings without a real description cannot be scored
# IND monthly gross income thresholds for highly skilled migrants, 2026 (excluding holiday allowance).
THRESHOLDS = {"over30": 5942, "under30": 4357, "reduced": 3122,
              "source": "https://ind.nl/en/required-amounts-income-requirements"}


def is_wanted(title: str) -> bool:
    return enrich.role_family(title) is not None


def select(postings: list[dict]) -> list[dict]:
    """Keep Dutch data roles; boards often repeat one role under several ids, so dedupe on company+title+city too."""
    seen, out = set(), []
    for p in postings:
        keys = {p["id"], (p["company"], p["title"].casefold(), p["city"])}
        if p["nl"] and is_wanted(p["title"]) and len(p["text"]) >= MIN_TEXT and not keys & seen:
            seen |= keys
            out.append(p)
    return out


def enrich_posting(p: dict, company: dict, register: list[str], register_loaded: bool, lexicon) -> dict:
    text = p["text"]
    legal = sponsors.match(company.get("ind", []), register)
    job = {k: v for k, v in p.items() if k != "nl"}
    return {**job,
            "family": enrich.role_family(p["title"]),
            "level": enrich.seniority(p["title"]),
            "sponsor": sponsors.status(legal, register_loaded),
            "salary": p["salary"] or enrich.parse_salary(text),
            "dutch_required": enrich.dutch_required(text),
            "skills": enrich.extract_skills(f"{p['title']}\n{text}", lexicon),
            "text": text if len(text) <= TEXT_CAP else text[:TEXT_CAP].rsplit(" ", 1)[0] + "…"}


def load_register() -> tuple[list[str], bool]:
    try:
        req = urllib.request.Request(sponsors.REGISTER_URL, headers={"User-Agent": sources.USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp:
            names = sponsors.parse_register(resp.read().decode("utf-8", "replace"))
    except Exception as exc:  # noqa: BLE001 - the register is optional; jobs still publish as "unknown"
        log.warning("IND register unavailable: %s", exc)
        return [], False
    if len(names) < 1000:
        log.warning("IND register looks incomplete (%d names); marking sponsors unknown", len(names))
        return [], False
    return names, True


def collect(companies: list[dict], register: list[str], register_loaded: bool) -> tuple[list[dict], list[dict]]:
    lexicon = enrich.load_lexicon()
    jobs, report = [], []
    for co in companies:
        try:
            kept = select(sources.fetch_company(co, is_wanted))
            jobs += [enrich_posting(p, co, register, register_loaded, lexicon) for p in kept]
            report.append({"company": co["name"], "found": len(kept), "error": None})
        except Exception as exc:  # noqa: BLE001 - one broken board must not sink the whole run
            log.warning("%s: %s", co["name"], exc)
            report.append({"company": co["name"], "found": 0, "error": str(exc)[:200]})
    return jobs, report


def write_output(out_dir, jobs: list[dict], report: list[dict], register_loaded: bool) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    data = {"generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "thresholds": THRESHOLDS, "register_loaded": register_loaded, "sources": report,
            "jobs": sorted(jobs, key=lambda j: j.get("posted") or "", reverse=True)}
    path = out / "jobs.json"
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="out")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    companies = json.loads(COMPANIES_PATH.read_text(encoding="utf-8"))["companies"]
    register, loaded = load_register()
    if not loaded:
        # Without the register every sponsor would read "unknown"; keep yesterday's file instead.
        log.error("IND register unavailable; nothing written")
        return 1
    jobs, report = collect(companies, register, loaded)
    if not jobs:
        log.error("no jobs found; nothing written")
        return 1
    path = write_output(args.out, jobs, report, loaded)
    log.info("wrote %d jobs from %d companies to %s", len(jobs), sum(1 for r in report if r["found"]), path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
