# Sponsor Scout by Advith Ashok (github.com/Advith023/sponsor-live-jobs). Copyright (c) 2026 Advith Ashok. All rights reserved. Not licensed for reuse; see LICENSE.
"""One-off: turn the Home Office FOI spreadsheet into data/foi_cos.json.

Source: Home Office response to FOI2025/12841 (22 December 2025), published on WhatDoTheyKnow:
https://www.whatdotheyknow.com/request/request_for_certificate_of_spons_2
Certificates of sponsorship ASSIGNED per organisation, by calendar year. Counts of 5 or fewer
are shown by the Home Office as "*". Blank means no certificates recorded that year.
Run: python scripts/build_foi.py   (needs openpyxl; output is committed, the refresh doesn't need it)
"""
from __future__ import annotations

import json
from pathlib import Path

import openpyxl


ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "foi" / "FOI2025-12841-annex.xlsx"
OUT = ROOT / "data" / "foi_cos.json"
YEARS = ["2023", "2024"]


def table(ws):
    rows = list(ws.iter_rows(values_only=True))
    h = next(i for i, r in enumerate(rows) if r[2] == "Organisation Name")
    cols = {str(c).strip(): i for i, c in enumerate(rows[h]) if c is not None}
    out = {}
    for r in rows[h + 1:]:
        name = r[2]
        if not name or name == "Grand Total":
            continue
        vals = []
        for y in YEARS:
            v = r[cols[y]]
            vals.append("*" if v == "*" else (int(v) if isinstance(v, (int, float)) else None))
        out.setdefault(str(name).strip(), []).append(vals)
    return out


def main():
    wb = openpyxl.load_workbook(SRC, read_only=True)
    sw, gbm = table(wb["FOI Data - Skilled Worker"]), table(wb["FOI Data - GBM"])
    exact, clash = {}, set()
    for kind, t in (("sw", sw), ("gbm", gbm)):
        for name, entries in t.items():
            if len(entries) > 1:  # the same name listed twice: can't tell them apart
                clash.add(name.lower()); continue
            # kept even when both years are blank: "on file, none recorded" differs from "not found"
            exact.setdefault(name.lower(), {})[kind] = entries[0]
    for k in clash:
        exact.pop(k, None)
    meta = {
        "years": YEARS,
        "measure": "Certificates of sponsorship assigned",
        "ref": "FOI2025/12841",
        "date": "22 December 2025",
        "extracted": "8 October 2025",
        "url": "https://www.whatdotheyknow.com/request/request_for_certificate_of_spons_2",
    }
    OUT.write_text(json.dumps({"meta": meta, "exact": exact}, separators=(",", ":")))
    print(f"organisations {len(exact):,}, ambiguous dropped {len(clash):,}")


if __name__ == "__main__":
    main()
