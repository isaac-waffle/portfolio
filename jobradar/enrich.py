"""Pure text helpers: clean HTML, classify the role, spot Dutch requirements, read salaries, extract skills.

Everything here is deterministic and network-free so it can be unit tested and mirrored in the browser
(site/assets/js/jobradar/core.js reads the same skill lexicon).
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

LEXICON_PATH = Path(__file__).resolve().parent.parent / "site" / "data" / "jobradar-skills.json"

# Yearly figures in Dutch job ads usually include the 8% holiday allowance; the IND threshold does not.
YEAR_TO_MONTH = 12.96
MONTH_RANGE = (1500, 20000)
YEAR_RANGE = (18000, 400000)

# ---------- HTML ----------

_BLOCK_END = re.compile(r"</(?:p|div|h[1-6]|ul|ol|section)>|<br\s*/?>", re.I)
_LI_OPEN = re.compile(r"<li[^>]*>", re.I)
_TAG = re.compile(r"<[^>]+>")


def html_to_text(raw: str | None) -> str:
    """Turn ATS HTML (sometimes escaped twice) into readable plain text with bullets."""
    if not raw:
        return ""
    s = raw
    for _ in range(3):
        if "&lt;" not in s:
            break
        s = html.unescape(s)
    s = _LI_OPEN.sub("\n• ", s)
    s = _BLOCK_END.sub("\n\n", s)
    s = _TAG.sub("", s)
    s = html.unescape(s).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in s.split("\n")]
    s = "\n".join(lines)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return re.sub(r"\n\n(?=• )", "\n", s).strip()


# ---------- role ----------

_EXCLUDE = re.compile(r"data cent(?:er|re)|data protection|privacy|security|financial analyst|recruit|product manager"
                      r"|solutions? architect|forward deployed|value engineer|reliability|designer|content|communicat"
                      r"|governance|accounting|sales|account (?:manager|executive)", re.I)
_FAMILIES = [
    ("ML / AI", re.compile(r"machine learning|\bml\b|mlops|deep learning|\bnlp\b|computer vision|\bllm|\bgenai\b"
                           r"|\bai (?:engineer|scientist|research|developer|specialist)", re.I)),
    ("Engineering", re.compile(r"data engineer|analytics engineer|data platform|\betl\b|big data|data architect", re.I)),
    ("Science", re.compile(r"data scien|quantitative research|\bquant\b|research scientist|statistician|decision scien", re.I)),
    ("Analytics", re.compile(r"data analy|product analy|business analy|business intelligence|\bbi\b|insights?\b|analytics"
                             r"|marketing analy|pricing analy|growth analy|commercial analy|operations analy", re.I)),
]


def role_family(title: str) -> str | None:
    """Return the data role family for a job title, or None if it is not a data role."""
    if not title or _EXCLUDE.search(title):
        return None
    return next((name for name, rx in _FAMILIES if rx.search(title)), None)


_LEVELS = [
    ("Intern", re.compile(r"\bintern(?:ship)?\b|\btrainee\b|\bstage\b|working student|werkstudent", re.I)),
    ("Lead", re.compile(r"\blead\b|\bhead\b|\bprincipal\b|\bmanager\b|\bdirector\b", re.I)),
    ("Senior", re.compile(r"\bsenior\b|\bsr\.?\b|\bstaff\b", re.I)),
    ("Junior", re.compile(r"\bjunior\b|\bjr\.?\b|\bgraduate\b|\bcampus\b|entry[- ]level|starter", re.I)),
    ("Mid", re.compile(r"\bmedior\b|\bmid\b", re.I)),
]


def seniority(title: str) -> str:
    return next((name for name, rx in _LEVELS if rx.search(title or "")), "Mid")


# ---------- Dutch ----------

_NL_WORDS = {"de", "het", "een", "en", "van", "je", "wij", "voor", "met", "op", "zijn", "bij", "ons", "jouw",
             "niet", "ook", "dat", "die", "naar", "als", "wat", "werk", "onze", "jij", "heb", "hebt", "wordt"}
_OPTIONAL = re.compile(r"\bplus\b|nice to have|advantage|bonus|not required|not a must|preferred|beneficial|helpful|\basset\b|pré", re.I)
_REQUIRED = re.compile(r"fluent|native|required|\bmust\b|proficien|excellent|strong command|\bspeak|written and spoken|\bc1\b|\bb2\b|essential", re.I)


def is_dutch_text(text: str) -> bool:
    words = re.findall(r"[a-zà-ÿ]+", (text or "").lower())
    hits = sum(1 for w in words if w in _NL_WORDS)
    return hits >= 5 and hits / max(len(words), 1) >= 0.08


def dutch_required(text: str) -> bool:
    """True when the posting is written in Dutch or asks for Dutch as a hard requirement."""
    if is_dutch_text(text):
        return True
    for sentence in re.split(r"[.!?\n•]", text or ""):
        if not re.search(r"\bdutch\b|\bnederlands\b", sentence, re.I):
            continue
        if _OPTIONAL.search(sentence):
            continue
        if _REQUIRED.search(sentence):
            return True
    return False


# ---------- salary ----------

_NUM = r"(\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?)\s?(k)?"
_SALARY = re.compile(
    r"(?:€|eur)\s?" + _NUM + r"(?:\s*(?:-|–|—|to|tot)\s*(?:€|eur)?\s?" + _NUM + r")?", re.I)
_MONTH = re.compile(r"month|maand|p/m|/m\b|\bpm\b", re.I)
_YEAR = re.compile(r"year|annual|annum|jaar|p\.a\.|/y\b|yearly", re.I)


def _to_number(digits: str, k: str | None) -> float:
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", digits):
        value = float(re.sub(r"[.,]", "", digits))
    else:
        value = float(digits.replace(",", "."))
    return value * 1000 if k else value


_PERK = re.compile(r"budget|allowance|bonus|stipend|reimburs|vergoeding|after \d+ years?", re.I)
_CONTEXT = re.compile(r"salar|compensation|\bpay\b|gross|bruto|salaris|range|package", re.I)


def _period_for(value: float, tail: str, inferable: bool) -> str | None:
    """Period from the words after the amount; magnitude only for a salary-labelled range."""
    if _MONTH.search(tail):
        return "month"
    if _YEAR.search(tail):
        return "year"
    if not inferable:
        return None
    if MONTH_RANGE[0] <= value <= MONTH_RANGE[1]:
        return "month"
    if YEAR_RANGE[0] <= value <= YEAR_RANGE[1]:
        return "year"
    return None


def salary_from_range(lo, hi, period: str) -> dict | None:
    """Build the salary record from a structured min/max (strings or numbers)."""
    try:
        vals = [int(float(v)) for v in (lo, hi) if v not in (None, "")]
    except (TypeError, ValueError):
        return None
    if not vals:
        return None
    low, high = vals[0], vals[-1]
    period = "year" if str(period).lower().startswith(("y", "1 y", "ann")) else "month"
    lo_ok, hi_ok = MONTH_RANGE if period == "month" else YEAR_RANGE
    if not lo_ok <= low <= hi_ok:
        return None
    monthly = low if period == "month" else round(low / YEAR_TO_MONTH)
    return {"min": low, "max": max(low, high), "period": period, "monthly_min": monthly}


def parse_salary(text: str) -> dict | None:
    """Find the first plausible euro salary (single value or range) in free text."""
    for m in _SALARY.finditer(text or ""):
        # "€60–80k": a k on the high end applies to the low end too
        low = _to_number(m.group(1), m.group(2) or (m.group(4) if m.group(3) else None))
        high = _to_number(m.group(3), m.group(4) or m.group(2)) if m.group(3) else low
        tail = re.split(r"[€\n]", (text or "")[m.end(): m.end() + 40], maxsplit=1)[0]
        if _PERK.search(tail):
            continue
        head = (text or "")[max(0, m.start() - 80): m.start()]
        period = _period_for(low, tail, bool(m.group(3)) and bool(_CONTEXT.search(head)))
        if period is None:
            continue
        rec = salary_from_range(low, high, period)
        if rec:
            return rec
    return None


# ---------- skills ----------

def load_lexicon(path: Path = LEXICON_PATH) -> list[tuple[str, re.Pattern]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for s in data["skills"]:
        flags = 0 if s.get("cs") else re.I
        out.append((s["name"], re.compile(r"(?<![A-Za-z0-9])(?:" + s["re"] + r")(?![A-Za-z0-9])", flags)))
    return out


def extract_skills(text: str, lexicon: list[tuple[str, re.Pattern]]) -> list[str]:
    """Canonical skill names found in the text, in lexicon order, without duplicates."""
    return [name for name, rx in lexicon if rx.search(text or "")]
