# Sponsor Scout by Advith Ashok (github.com/Advith023/sponsor-live-jobs). Copyright (c) 2026 Advith Ashok. All rights reserved. Not licensed for reuse; see LICENSE.
"""Sponsorship insights for each employer on the site: register licence details plus
published Home Office figures (data/foi_cos.json, built by scripts/build_foi.py).
Matches names exactly, or by a normalised name only when that is unambiguous; anything
else gets no figures rather than possibly wrong ones. Writes site/data/insights.json."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOI = ROOT / "data" / "foi_cos.json"
OUT = ROOT / "site" / "data" / "insights.json"


def norm(s: str) -> str:
    s = str(s).lower().replace("&", " and ")
    s = re.sub(r"\bpublic limited company\b", "plc", s)
    s = re.sub(r"\blimited\b", "ltd", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def build(jobs: list[dict]) -> dict:
    try:
        foi = json.loads(FOI.read_text())
    except Exception:
        foi = {"meta": {}, "exact": {}}
    # normalised names, kept only where exactly one organisation has that name
    loose, seen = {}, {}
    for name, rec in foi["exact"].items():
        k = norm(name); seen[k] = seen.get(k, 0) + 1; loose[k] = rec
    loose = {k: v for k, v in loose.items() if seen[k] == 1}
    out = {}
    for j in jobs:
        sp = j.get("sp")
        if not sp or sp in out:
            continue
        hit = foi["exact"].get(sp.strip().lower()) or loose.get(norm(sp))
        rec = {"rt": j.get("rt", ""), "town": j.get("town", "")}
        if hit:
            rec.update({k: v for k, v in hit.items() if k in ("sw", "gbm")})
        out[sp] = rec
    return {"meta": foi.get("meta", {}), "co": out}


def write(jobs: list[dict]) -> None:
    OUT.write_text(json.dumps(build(jobs), ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    data = json.loads((ROOT / "site" / "data" / "jobs.json").read_text())
    write(data["jobs"])
    co = json.loads(OUT.read_text())["co"]
    print(f"{len(co):,} employers, {sum(1 for v in co.values() if 'sw' in v):,} with figures")
