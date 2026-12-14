# Sponsor Scout by Advith Ashok (github.com/Advith023/sponsor-live-jobs). Copyright (c) 2026 Advith Ashok. All rights reserved. Not licensed for reuse; see LICENSE.
"""Static employer pages so search engines can read what the site holds.

Runs in the deploy job (not committed): reads site/data/jobs.json and site/data/insights.json,
writes site/company/<slug>/index.html for every employer with a live role, an A to Z index at
site/company/index.html, and a full site/sitemap.xml. Standard library only.

Wording rules: neutral and sourced. Say what the register and the published figures record,
link each source, and never say whether a role will be sponsored."""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
from urllib.parse import quote
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
OUT = SITE / "company"
BASE = "https://advith023.github.io/sponsor-live-jobs/"
BUILD = "ss6460bf0ecc"
REG_URL = "https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers"
RATING_URL = "https://www.gov.uk/uk-visa-sponsorship-employers/your-licence-rating"
MAX_LISTED = 200
HIDDEN = ("u", "x")  # unlikely to qualify, or removed by the owner

e = lambda s: html.escape(str(s or ""), quote=True)


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower().replace("&", " and ")).strip("-")
    return s or "employer"


def fig(v) -> str:
    if v is None:
        return "none recorded"
    if v == "*":
        return "5 or fewer"
    return f"{v:,}"


def reg_date(url: str) -> str:
    m = re.search(r"(\d{4}-\d{2}-\d{2})", url or "")
    if not m:
        return ""
    return datetime.strptime(m.group(1), "%Y-%m-%d").strftime("%-d %B %Y")


def page(title: str, desc: str, canonical: str, body: str, depth: int, ld: dict | None = None) -> str:
    up = "../" * depth
    ld_tag = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n' if ld else ""
    return f"""<!DOCTYPE html>
<!-- Sponsor Scout by Advith Ashok. Copyright (c) 2026 Advith Ashok. All rights reserved. build {BUILD} -->
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="author" content="Advith Ashok">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Sponsor Scout">
<meta property="og:locale" content="en_GB">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(canonical)}">
<meta property="og:image" content="{BASE}og.png">
<meta name="twitter:card" content="summary_large_image">
{ld_tag}<link rel="icon" href="{up}logo.svg" type="image/svg+xml">
<link rel="stylesheet" href="{up}style.css">
</head>
<body>
<header class="hero"><div class="wrap"><div class="brand"><img class="logo" src="{up}logo.svg" alt=""><span>Sponsor Scout</span><a class="navlink" href="{up}">Find jobs</a><a class="navlink" href="{up}company/">Employers</a><a class="navlink" href="{up}about/">About</a></div></div></header>
<main class="cpage">
{body}
</main>
<footer class="wrap foot">
<p><strong>Not immigration advice.</strong> Check your own eligibility on <a href="https://www.gov.uk/skilled-worker-visa" rel="noopener">gov.uk</a>. Listings come from employers' own careers pages and may close at any time.</p>
<p>Sponsor data: <a href="{REG_URL}" rel="noopener">Register of licensed sponsors: workers</a>. Contains public sector information licensed under the <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/" rel="noopener">Open Government Licence v3.0</a>.</p>
<p>© 2026 Advith Ashok</p>
</footer>
</body>
</html>
"""


def company_body(name: str, slug: str, jobs: list[dict], rec: dict, meta: dict, regd: str) -> tuple[str, str, dict]:
    sp = jobs[0].get("sp") or name
    rt = rec.get("rt") or jobs[0].get("rt") or ""
    town = (rec.get("town") or jobs[0].get("town") or "").title()
    n = len(jobs)
    rating = re.sub(r"^Worker\s*\((.*)\)$", r"\1", rt) if rt else ""
    parts = [f'<p class="crumbs"><a href="../../">Sponsor Scout</a> › <a href="../">Employers</a> › {e(name)}</p>',
             f"<h1>Does {e(name)} sponsor UK visas?</h1>"]
    facts = [f'<p><strong>Sponsor licence:</strong> {e(sp)}{" (" + e(town) + ")" if town else ""} is on the Home Office '
             f'<a href="{REG_URL}" rel="noopener">register of licensed sponsors</a> for the Worker route'
             f'{", with " + ("an " if rating[:1] in "AEIOU" else "a ") + e(rating) if rating else ""}'
             f'{", as published on " + e(regd) if regd else ""}.</p>']
    if re.search(r"B rating", rt, re.I):
        facts.append(f'<p class="note">GOV.UK guidance explains <a href="{RATING_URL}" rel="noopener">what a B rating means</a> for new sponsorship. Please check the register for the latest status.</p>')
    years = meta.get("years") or ["2023", "2024"]
    src = (f'Home Office figures released under Freedom of Information (<a href="{e(meta.get("url"))}" rel="noopener">'
           f'{e(meta.get("ref", "FOI request"))}</a>, {e(meta.get("date", ""))})')
    sw = rec.get("sw")
    if sw:
        line = " and ".join(f"{fig(v)} in {y}" for y, v in zip(years, sw))
        facts.append(f"<p><strong>Skilled Worker certificates of sponsorship assigned:</strong> {line}, according to {src}.</p>")
        gbm = rec.get("gbm")
        if gbm and any(v is not None for v in gbm):
            facts.append(f"<p><strong>Global Business Mobility certificates assigned:</strong> "
                         + " and ".join(f"{fig(v)} in {y}" for y, v in zip(years, gbm)) + ", from the same source.</p>")
        if "*" in sw or (gbm and "*" in gbm):
            facts.append('<p class="note">The Home Office doesn\'t publish exact figures of 5 or fewer, to protect the people involved.</p>')
    else:
        facts.append(f"<p><strong>Published figures:</strong> we found no figures matched to this employer's registered name in {src}. "
                     "That can mean the figures are listed under a different name, so it isn't evidence either way.</p>")
    facts.append('<p class="note">A licence means an employer can sponsor. Whether a particular role is sponsored is the employer\'s decision, '
                 "so confirm with the recruiter before you apply. Spotted a mistake, or are you this employer? Use the Feedback button on the "
                 '<a href="../../">main site</a>.</p>')
    parts.append('<section class="facts">' + "".join(facts) + "</section>")
    shown = jobs[:MAX_LISTED]
    parts.append(f"<h2>{n:,} live role{'s' if n != 1 else ''} at {e(name)}</h2>")
    items = []
    for j in shown:
        bits = [j.get("l"), j.get("s"), j.get("ty")]
        posted = (j.get("p") or "")[:10]
        if posted:
            bits.append("posted " + datetime.strptime(posted, "%Y-%m-%d").strftime("%-d %b %Y"))
        items.append(f'<li><a href="{e(j.get("u"))}" rel="nofollow noopener" target="_blank">{e(j.get("t"))}</a>'
                     f'<div class="m">{e(" · ".join(b for b in bits if b))}</div></li>')
    parts.append('<ol class="jobs">' + "".join(items) + "</ol>")
    more = f" (showing the newest {MAX_LISTED})" if n > MAX_LISTED else ""
    parts.append(f'<p><a class="btn" href="../../?q={e(quote(name))}">Search, filter and match your CV against {e(name)} roles{more} →</a></p>')
    parts.append('<p class="note">Roles that look unlikely to qualify for sponsorship (part-time, temporary, or below the Skilled Worker skill level) '
                 'are left off this page. You can see them on the main site under "Include roles unlikely to qualify".</p>')
    desc = (f"{name} is on the UK register of licensed visa sponsors{' (' + rating + ')' if rating else ''}. "
            f"See {n:,} live role{'s' if n != 1 else ''} from its careers page and published Home Office sponsorship figures for {' and '.join(years)}.")
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Sponsor Scout", "item": BASE},
        {"@type": "ListItem", "position": 2, "name": "Employers", "item": BASE + "company/"},
        {"@type": "ListItem", "position": 3, "name": name, "item": f"{BASE}company/{slug}/"}]}
    return "\n".join(parts), desc, ld


def main() -> int:
    data = json.loads((SITE / "data" / "jobs.json").read_text())
    try:
        ins = json.loads((SITE / "data" / "insights.json").read_text())
    except Exception:
        ins = {"meta": {}, "co": {}}
    regd = reg_date(data.get("register", ""))
    groups: dict[str, list[dict]] = {}
    for j in data.get("jobs", []):
        if j.get("el") in HIDDEN or not j.get("c") or not j.get("u"):
            continue
        groups.setdefault(j["c"].strip(), []).append(j)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    used: set[str] = set()
    index = []
    for name in sorted(groups, key=str.lower):
        jobs = sorted(groups[name], key=lambda j: j.get("p") or "", reverse=True)
        slug = base = slugify(name)
        i = 2
        while slug in used:
            slug = f"{base}-{i}"; i += 1
        used.add(slug)
        rec = ins.get("co", {}).get(jobs[0].get("sp"), {})
        body, desc, ld = company_body(name, slug, jobs, rec, ins.get("meta", {}), regd)
        d = OUT / slug
        d.mkdir()
        (d / "index.html").write_text(page(f"Does {name} sponsor visas? Licence, figures and live jobs | Sponsor Scout",
                                           desc, f"{BASE}company/{slug}/", body, 2, ld))
        index.append((name, slug, len(jobs)))
    # A to Z index
    letters: dict[str, list] = {}
    for name, slug, n in index:
        k = name[0].upper() if name[0].isalpha() else "#"
        letters.setdefault(k, []).append((name, slug, n))
    nav = '<p class="az">' + "".join(f'<a href="#l-{k}">{k}</a>' for k in letters) + "</p>"
    secs = "".join(f'<h2 id="l-{k}">{k}</h2><ul class="cos">' + "".join(
        f'<li><a href="{s}/">{e(nm)}</a> <span class="small">({n:,})</span></li>' for nm, s, n in v) + "</ul>"
        for k, v in letters.items())
    total = sum(n for *_, n in index)
    body = (f'<p class="crumbs"><a href="../">Sponsor Scout</a> › Employers</p><h1>UK visa sponsors hiring now, A to Z</h1>'
            f"<p>{len(index):,} employers on the Home Office register of licensed sponsors with {total:,} live roles on their own careers pages"
            f"{', as of ' + e(regd) if regd else ''}. Each page shows the employer's licence, published sponsorship figures with sources, and its live roles.</p>"
            + nav + secs)
    (OUT / "index.html").write_text(page("UK visa sponsors hiring now, A to Z | Sponsor Scout",
                                         f"{len(index):,} licensed UK visa sponsors with live roles, each with its licence details, published Home Office sponsorship figures and current openings.",
                                         BASE + "company/", body, 1))
    # sitemap
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    urls = [(BASE, "daily"), (BASE + "company/", "daily"), (BASE + "about/", "monthly"), (BASE + "tracker/", "monthly")]
    urls += [(f"{BASE}company/{s}/", "daily") for _, s, _ in index]
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod><changefreq>{c}</changefreq></url>\n" for u, c in urls)
                                      + "</urlset>\n")
    print(f"Employer pages: {len(index):,}, sitemap URLs: {len(urls):,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
