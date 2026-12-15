# Sponsor Scout by Advith Ashok (github.com/Advith023/sponsor-live-jobs). Copyright (c) 2026 Advith Ashok. All rights reserved. Not licensed for reuse; see LICENSE.
"""Advertised pay, compared with the Skilled Worker salary minimums.

parse(salary_field, description) -> [low, high] in £ a year, or None.
Only £ figures that read as a salary count: the salary field itself, or a figure in the
advert text next to words like "salary", "per annum" or "a year". Bonus, equity,
commission and OTE figures are ignored, because only guaranteed basic pay counts.
Hourly pay is turned into a yearly figure at 37.5 hours a week, 52 weeks.

The site compares the result with RULES. It never knows the job's occupation code,
so it can't check the going rate, and it says so next to every result."""
from __future__ import annotations

import re

RULES = {
    "general": 41700,
    "new_entrant": 33400,
    "since": "22 July 2025",
    "url": "https://www.gov.uk/skilled-worker-visa/your-job",
}
HOURS_A_YEAR = 37.5 * 52

_NUM = r"(\d{2,3}(?:[.,]\d{1,3})?)\s*(k|,\d{3})?"
_RANGE = re.compile(r"£\s?" + _NUM + r"(?:\s*(?:-|to|–|—)\s*£?\s?" + _NUM + r")?", re.I)
_HOURLY = re.compile(r"per hour|an hour|p/?h\b|/\s?h(?:ou)?r\b|hourly", re.I)
_SALARY_WORDS = re.compile(r"salary|per annum|\bp\.?\s?a\.?\b|a year|per year|annual|annually|base pay|basic pay|pay range|"
                           r"compensation|paying|starting at|/\s?year|/\s?yr|per hour|an hour|hourly", re.I)
_NOT_BASIC = re.compile(r"bonus|equity|commission|\bote\b|on target|revenue|funding|raised|million|\bbn\b|budget|"
                        r"allowance|relocation|referral|signing|pension|sign-on|stipend|per day|a day|day rate|daily", re.I)


def _amount(n: str, suffix: str | None) -> float:
    n = n.replace(",", ".") if suffix is None and "," in n and len(n.split(",")[1]) != 3 else n.replace(",", "")
    v = float(n)
    if suffix:
        s = suffix.lower()
        if s == "k":
            v *= 1000
        else:  # ",000" style
            v = v * 1000 + int(s[1:])
    return v


def _from(match: re.Match, hourly: bool) -> list[int] | None:
    a, ak, b, bk = match.groups()
    lo = _amount(a, ak)
    hi = _amount(b, bk or ak) if b else lo
    if b and not (bk or ak) and lo >= 1000 and hi < 1000:  # "£40,000 - 50" is not a range
        hi = lo
    if hourly:
        if not (8 <= lo <= 250):
            return None
        lo, hi = lo * HOURS_A_YEAR, hi * HOURS_A_YEAR
    if not (12000 <= lo <= 600000) or hi < lo or hi > 1000000:
        return None
    return [int(round(lo, -2)), int(round(hi, -2))]


def parse(salary: str | None, desc: str | None = "") -> list[int] | None:
    s = (salary or "").strip()
    if s and "£" in s:
        head = re.split(r"•|\|", s)[0]
        m = _RANGE.search(head)
        if m:
            got = _from(m, bool(_HOURLY.search(head)))
            if got:
                return got
    text = desc or ""
    if "£" not in text:
        return None
    for m in _RANGE.finditer(text):
        window = text[max(0, m.start() - 60): m.end() + 40]
        before = re.split(r"[.;\n]", text[max(0, m.start() - 25): m.start()])[-1]
        after = " ".join(re.split(r"[.;,(\n]", text[m.end(): m.end() + 20])[0].split()[:2])
        if not _SALARY_WORDS.search(window) or _NOT_BASIC.search(before) or _NOT_BASIC.search(after):
            continue
        got = _from(m, bool(_HOURLY.search(text[m.end(): m.end() + 20])))
        if got:
            return got
    return None


def verdict(p: list[int] | None) -> str:
    """ok: meets £41,700 · range: the range spans it · ne: £33,400 to £41,700 · low: below £33,400 · '' unknown."""
    if not p:
        return ""
    lo, hi = p
    if lo >= RULES["general"]:
        return "ok"
    if hi >= RULES["general"]:
        return "range"
    if hi >= RULES["new_entrant"]:
        return "ne"
    return "low"
