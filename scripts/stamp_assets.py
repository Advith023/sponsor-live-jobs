# Sponsor Scout by Advith Ashok (github.com/Advith023/sponsor-live-jobs). Copyright (c) 2026 Advith Ashok. All rights reserved. Not licensed for reuse; see LICENSE.
"""Give each page the exact version of the code and styles it was published with.

Browsers may keep a file for 10 minutes. After an update, a page could load with an older script, or the
other way round, and stop working. This turns app.js into app.js?v=1a2b3c4d5e, where the code comes from
the file's contents: when a file changes, its address changes, so a new page never uses an old copy.

Runs in the deploy job only, on the copy being published. Nothing it writes is committed.
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
# Our own .js and .css files in src="…" or href="…". Links to other sites have a colon or start with //.
ASSET = re.compile(r'\b(src|href)="(?!//)([^":?#]+\.(?:js|css))(?:\?v=\w+)?"')


def stamp(site: Path = SITE) -> int:
    """Stamp every page under `site`. Returns how many links were given a version."""
    versions: dict[Path, str] = {}
    count = 0

    def add(page: Path, m: re.Match) -> str:
        nonlocal count
        target = (page.parent / m[2]).resolve()
        if not target.is_file():
            return m[0]
        if target not in versions:
            versions[target] = hashlib.sha256(target.read_bytes()).hexdigest()[:10]
        count += 1
        return f'{m[1]}="{m[2]}?v={versions[target]}"'

    for page in site.rglob("*.html"):
        old = page.read_text()
        new = ASSET.sub(lambda m: add(page, m), old)
        if new != old:
            page.write_text(new)
    return count


if __name__ == "__main__":
    print(f"Versioned links: {stamp():,}")
    sys.exit(0)
