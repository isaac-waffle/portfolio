"""The IND public register of recognised sponsors (regular labour and highly skilled migrants)."""
from __future__ import annotations

import html
import re

REGISTER_URL = "https://ind.nl/en/public-register-recognised-sponsors/public-register-work"

# Each row starts with the organisation cell (<th scope="row"> on the live page, <td> in older markup);
# the header row uses scope="col" and is skipped.
_ROW = re.compile(r"<tr[^>]*>\s*<t[hd](?![^>]*scope=\"col\")[^>]*>(.*?)</t[hd]>", re.S | re.I)
_TAG = re.compile(r"<[^>]+>")


def parse_register(page: str) -> list[str]:
    """Organisation names from the register table (header row uses <th>, so it is skipped)."""
    names = (html.unescape(_TAG.sub("", m)).strip() for m in _ROW.findall(page or ""))
    return [n for n in names if n]


def match(configured: list[str], names: list[str]) -> str | None:
    """First configured legal name that appears on the register (case-insensitive exact match)."""
    index = {n.casefold(): n for n in names}
    return next((index[c.casefold()] for c in configured or [] if c.casefold() in index), None)


def status(legal_name: str | None, register_loaded: bool) -> dict:
    if not register_loaded:
        return {"status": "unknown", "name": None}
    return {"status": "yes" if legal_name else "no", "name": legal_name}
