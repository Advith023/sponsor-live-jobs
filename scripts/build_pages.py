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


def pay_text(j: dict, rules: dict) -> str:
    p = j.get("pay")
    if not p:
        return ""
    lo, hi = p
    k = lambda v: f"£{v / 1000:.1f}k".replace(".0k", "k")
    shown = k(lo) if lo == hi else f"{k(lo)} to {k(hi)}"
    g, ne = rules.get("general", 41700), rules.get("new_entrant", 33400)
    if lo >= g:
        return f"{shown}, meets the {k(g)} visa minimum"
    if hi >= g:
        return f"{shown}, top of range meets the {k(g)} minimum"
    if hi >= ne:
        return f"{shown}, below {k(g)}: new entrant rate only"
    return f"{shown}, below the visa minimums"


def job_items(jobs: list[dict], rules: dict, co_link: dict | None = None, up: str = "") -> str:
    items = []
    for j in jobs:
        bits = [j.get("l")]
        if co_link is not None:
            slug = co_link.get(j.get("c", "").strip())
            co = f'<a href="{up}company/{slug}/">{e(j.get("c"))}</a>' if slug else e(j.get("c"))
        else:
            co = ""
        pt = pay_text(j, rules) or (j.get("s") if j.get("s") and "£" not in j.get("s") else "")
        bits += [pt, j.get("ty")]
        posted = (j.get("p") or "")[:10]
        if posted:
            try:
                bits.append("posted " + datetime.strptime(posted, "%Y-%m-%d").strftime("%-d %b %Y"))
            except ValueError:
                pass
        if j.get("nr"):  # kept from an earlier refresh, see hold_jobs() in fetch_jobs.py
            bits.append("not refreshed since " + datetime.fromisoformat(j["nr"]).strftime("%-d %b"))
        meta = e(" · ".join(b for b in bits if b))
        items.append(f'<li><a href="{e(j.get("u"))}" rel="nofollow noopener" target="_blank">{e(j.get("t"))}</a>'
                     f'<div class="m">{co + " · " if co else ""}{meta}</div></li>')
    return '<ol class="jobs">' + "".join(items) + "</ol>"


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
<header class="hero"><div class="wrap"><div class="brand"><img class="logo" src="{up}logo.svg" alt=""><span>Sponsor Scout</span><a class="navlink" href="{up}">Find jobs</a><a class="navlink" href="{up}hiring-now/">Hiring now</a><a class="navlink" href="{up}{DIR}/">By role and city</a><a class="navlink" href="{up}company/">Employers</a><a class="navlink" href="{up}about/">About</a></div></div></header>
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


def company_body(name: str, slug: str, jobs: list[dict], rec: dict, meta: dict, regd: str, rules: dict) -> tuple[str, str, dict]:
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
    parts.append(job_items(shown, rules))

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


ROLES = [  # (slug, label, title pattern)
    ("data-analyst", "Data analyst", r"data analyst|analytics analyst|insight analyst|bi analyst|business intelligence analyst"),
    ("data-scientist", "Data scientist", r"data scien"),
    ("data-engineer", "Data engineer", r"data engineer|analytics engineer"),
    ("machine-learning-engineer", "Machine learning engineer", r"machine learning|\bml engineer|\bai engineer|\bml ops|mlops"),
    ("software-engineer", "Software engineer", r"software (?:engineer|developer)|\bdeveloper\b|back[- ]?end|front[- ]?end|full[- ]?stack|\bios engineer|android engineer"),
    ("devops-engineer", "DevOps and cloud engineer", r"devops|site reliability|\bsre\b|platform engineer|cloud engineer|infrastructure engineer"),
    ("security-engineer", "Cyber security", r"security engineer|cyber|information security|security analyst"),
    ("product-manager", "Product manager", r"product manager|product owner|head of product"),
    ("project-manager", "Project manager", r"project manager|programme manager|delivery manager"),
    ("business-analyst", "Business analyst", r"business analyst"),
    ("quant", "Quantitative analyst", r"\bquant\b|quantitative"),
    ("accountant", "Accountant", r"accountant|accounting"),
    ("financial-analyst", "Financial analyst", r"financial analyst|finance analyst|fp&a|investment analyst"),
    ("marketing", "Marketing", r"marketing"),
    ("sales", "Sales", r"account executive|\bsales\b(?!force)|business development"),
    ("designer", "Designer", r"designer|\bux\b|\bui\b"),
    ("hr-and-recruitment", "HR and recruitment", r"\bhr\b|human resources|people partner|recruiter|talent acquisition"),
    ("customer-success", "Customer success", r"customer success"),
    ("nurse", "Nurse", r"\bnurse|nursing"),
    ("doctor", "Doctor", r"\bdoctor|physician|psychiatrist|surgeon|registrar|\bgp\b"),
    ("pharmacist", "Pharmacist", r"pharmacist"),
    ("solicitor", "Solicitor and lawyer", r"solicitor|lawyer|legal counsel|barrister"),
    ("engineer", "Engineering (mechanical, electrical, civil)", r"mechanical engineer|electrical engineer|civil engineer|structural engineer|electronics engineer|hardware engineer"),
    ("research-scientist", "Research scientist", r"research scientist|research engineer|(?<!data )scientist"),
    ("teacher", "Teacher and lecturer", r"teacher|lecturer"),
]
CITIES = [  # (slug, label, location pattern)
    ("london", "London", r"london|canary wharf"), ("manchester", "Manchester", r"manchester|salford"),
    ("birmingham", "Birmingham", r"birmingham"), ("leeds", "Leeds", r"leeds"), ("bristol", "Bristol", r"bristol"),
    ("edinburgh", "Edinburgh", r"edinburgh"), ("glasgow", "Glasgow", r"glasgow"), ("cambridge", "Cambridge", r"cambridge"),
    ("oxford", "Oxford", r"oxford"), ("reading", "Reading", r"reading"), ("milton-keynes", "Milton Keynes", r"milton keynes"),
    ("cardiff", "Cardiff", r"cardiff"), ("belfast", "Belfast", r"belfast"), ("newcastle", "Newcastle", r"newcastle"),
    ("sheffield", "Sheffield", r"sheffield"), ("nottingham", "Nottingham", r"nottingham"), ("liverpool", "Liverpool", r"liverpool"),
    ("leicester", "Leicester", r"leicester"), ("southampton", "Southampton", r"southampton"), ("brighton", "Brighton", r"brighton"),
    ("aberdeen", "Aberdeen", r"aberdeen"), ("coventry", "Coventry", r"coventry"), ("bath", "Bath", r"\bbath\b"),
    ("exeter", "Exeter", r"exeter"), ("bury-st-edmunds", "Bury St Edmunds", r"bury st\.? edmunds"),
]
_NOT_UK_PART = re.compile(r"united states|\busa?\b|canada|australia|ontario|new south wales|,\s*(?:pa|nc|ma|nh|al|vt|mn|md|ct|va)\b|alabama|massachusetts|pennsylvania|maryland", re.I)
MIN_ROLE, MIN_CITY, MIN_PAIR = 5, 10, 5
DIR = "visa-sponsorship-jobs"


def in_city(loc: str, rx: re.Pattern) -> bool:
    return any(rx.search(p) and not _NOT_UK_PART.search(p) for p in re.split(r"\s*[/;|]\s*", loc or ""))


def listing_page(title: str, h1: str, intro: str, jobs: list[dict], rules: dict, co_link: dict, crumbs: str,
                 related: str, search_q: str, depth: int, canonical: str, desc: str) -> str:
    up = "../" * depth
    n = len(jobs)
    more = f" (showing the newest {min(n, 100)})" if n > 100 else ""
    body = (f'<p class="crumbs">{crumbs}</p><h1>{e(h1)}</h1><p>{intro}</p>'
            f"<h2>{n:,} live role{'s' if n != 1 else ''}{more}</h2>" + job_items(jobs[:100], rules, co_link, up)
            + f'<p><a class="btn" href="{up}?{search_q}">Search, filter and match your CV against these roles →</a></p>'
            + '<p class="note">Every employer here is on the Home Office register of licensed sponsors. A licence means an employer can sponsor; '
              "whether a particular role is sponsored is the employer's decision, so confirm with the recruiter before you apply. "
              'Roles that look unlikely to qualify (part-time, temporary, or below the Skilled Worker skill level) are left off.</p>'
            + related)
    return page(title, desc, canonical, body, depth)


def build_listings(vis: list[dict], rules: dict, co_link: dict, regd: str) -> list[str]:
    root = SITE / DIR
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    newest = lambda js: sorted(js, key=lambda j: j.get("p") or "", reverse=True)
    roles = {slug: (lab, [j for j in vis if re.search(rx, j.get("t", ""), re.I)]) for slug, lab, rx in ROLES}
    cities = {slug: (lab, [j for j in vis if in_city(j.get("l", ""), re.compile(rx, re.I))]) for slug, lab, rx in CITIES}
    roles = {k: v for k, v in roles.items() if len(v[1]) >= MIN_ROLE}
    cities = {k: v for k, v in cities.items() if len(v[1]) >= MIN_CITY}
    asof = f", as of {regd}" if regd else ""
    urls = []
    pairs: dict[str, list] = {}
    for rs, (rl, rjobs) in roles.items():
        for cs, (cl, cjobs) in cities.items():
            ids = {id(j) for j in cjobs}
            both = [j for j in rjobs if id(j) in ids]
            if len(both) >= MIN_PAIR:
                pairs.setdefault(rs, []).append((cs, cl, both))
    crumb0 = lambda up: f'<a href="{up}">Sponsor Scout</a> › <a href="{up}{DIR}/">Jobs by role and city</a>'
    # role pages and role + city pages
    for rs, (rl, rjobs) in roles.items():
        sub = pairs.get(rs, [])
        rel = ""
        if sub:
            rel = (f"<h2>{e(rl)} jobs by city</h2><p class=\"az\">" + "".join(
                f'<a href="{cs}/">{e(cl)} ({len(js):,})</a>' for cs, cl, js in sorted(sub, key=lambda x: -len(x[2]))) + "</p>")
        d = root / rs
        d.mkdir()
        (d / "index.html").write_text(listing_page(
            f"{rl} visa sponsorship jobs in the UK | Sponsor Scout", f"{rl} jobs at UK licensed visa sponsors",
            f"{len(rjobs):,} live {rl.lower()} roles at employers on the Home Office register of licensed sponsors, straight from their own careers pages{asof}.",
            newest(rjobs), rules, co_link, crumb0("../../") + f" › {e(rl)}", rel, "q=" + quote(rl.lower()), 2,
            f"{BASE}{DIR}/{rs}/", f"{len(rjobs):,} live {rl.lower()} jobs at UK employers licensed to sponsor Skilled Worker visas, with links to apply on each company's own site."))
        urls.append(f"{BASE}{DIR}/{rs}/")
        for cs, cl, both in sub:
            dd = d / cs
            dd.mkdir()
            rel2 = f'<p>More: <a href="../">all {e(rl.lower())} jobs</a> · <a href="../../{cs}/">all jobs in {e(cl)}</a></p>'
            (dd / "index.html").write_text(listing_page(
                f"{rl} visa sponsorship jobs in {cl} | Sponsor Scout", f"{rl} jobs in {cl} at licensed visa sponsors",
                f"{len(both):,} live {rl.lower()} roles in {e(cl)} at employers on the Home Office register of licensed sponsors{asof}.",
                newest(both), rules, co_link, crumb0("../../../") + f' › <a href="../">{e(rl)}</a> › {e(cl)}', rel2,
                "q=" + quote(rl.lower()) + "&loc=" + quote(cl), 3, f"{BASE}{DIR}/{rs}/{cs}/",
                f"{len(both):,} live {rl.lower()} jobs in {cl} at employers licensed to sponsor Skilled Worker visas, straight from their careers pages."))
            urls.append(f"{BASE}{DIR}/{rs}/{cs}/")
    # city pages
    for cs, (cl, cjobs) in cities.items():
        here = [(rs, roles[rs][0], js) for rs, lst in pairs.items() for c2, _, js in lst if c2 == cs]
        rel = ""
        if here:
            rel = (f"<h2>Jobs in {e(cl)} by role</h2><p class=\"az\">" + "".join(
                f'<a href="../{rs}/{cs}/">{e(rl)} ({len(js):,})</a>' for rs, rl, js in sorted(here, key=lambda x: -len(x[2]))) + "</p>")
        d = root / cs
        d.mkdir()
        (d / "index.html").write_text(listing_page(
            f"Visa sponsorship jobs in {cl} | Sponsor Scout", f"Jobs in {cl} at licensed visa sponsors",
            f"{len(cjobs):,} live roles in {e(cl)} at employers on the Home Office register of licensed sponsors, straight from their own careers pages{asof}.",
            newest(cjobs), rules, co_link, crumb0("../../") + f" › {e(cl)}", rel, "loc=" + quote(cl), 2,
            f"{BASE}{DIR}/{cs}/", f"{len(cjobs):,} live jobs in {cl} at UK employers licensed to sponsor Skilled Worker visas, with links to apply on each company's own site."))
        urls.append(f"{BASE}{DIR}/{cs}/")
    # index
    body = (f'<p class="crumbs"><a href="../">Sponsor Scout</a> › Jobs by role and city</p><h1>UK visa sponsorship jobs by role and city</h1>'
            f"<p>Live roles at employers on the Home Office register of licensed sponsors{asof}. Pick a role or a city.</p>"
            "<h2>By role</h2><ul class=\"cos\">" + "".join(f'<li><a href="{rs}/">{e(rl)}</a> <span class="small">({len(js):,})</span></li>'
                                                     for rs, (rl, js) in sorted(roles.items(), key=lambda x: -len(x[1][1]))) + "</ul>"
            "<h2>By city</h2><ul class=\"cos\">" + "".join(f'<li><a href="{cs}/">{e(cl)}</a> <span class="small">({len(js):,})</span></li>'
                                                     for cs, (cl, js) in sorted(cities.items(), key=lambda x: -len(x[1][1]))) + "</ul>")
    (root / "index.html").write_text(page("UK visa sponsorship jobs by role and city | Sponsor Scout",
                                          "Browse live UK jobs at licensed visa sponsors by role (data, software, finance, healthcare and more) and by city.",
                                          f"{BASE}{DIR}/", body, 1))
    return [f"{BASE}{DIR}/"] + urls


def build_hiring_now(vis: list[dict], co_link: dict, generated: str) -> str:
    try:
        end = datetime.fromisoformat(generated.replace("Z", "+00:00"))
    except Exception:
        end = datetime.now(timezone.utc)
    start = end.timestamp() - 7 * 86400
    week = []
    for j in vis:
        try:
            if datetime.fromisoformat((j.get("p") or "").replace("Z", "+00:00")).timestamp() >= start:
                week.append(j)
        except Exception:
            continue
    by_co: dict[str, int] = {}
    for j in week:
        by_co[j["c"].strip()] = by_co.get(j["c"].strip(), 0) + 1
    top = sorted(by_co.items(), key=lambda x: (-x[1], x[0].lower()))[:30]
    cats: dict[str, int] = {}
    for j in week:
        if j.get("cat") and j["cat"] != "Other":
            cats[j["cat"]] = cats.get(j["cat"], 0) + 1
    span = f"{datetime.fromtimestamp(start, timezone.utc).strftime('%-d %B')} to {end.strftime('%-d %B %Y')}"
    rows = "".join(f'<li><a href="../company/{co_link[c]}/">{e(c)}</a> <span class="small">({n:,} new role{"s" if n != 1 else ""})</span></li>'
                   if c in co_link else f"<li>{e(c)} ({n:,})</li>" for c, n in top)
    catrows = "".join(f"<li>{e(c)}: {n:,}</li>" for c, n in sorted(cats.items(), key=lambda x: -x[1])[:10])
    body = (f'<p class="crumbs"><a href="../">Sponsor Scout</a> › Hiring now</p><h1>UK visa sponsors hiring the most this week</h1>'
            f"<p>{len(week):,} roles were posted by {len(by_co):,} licensed sponsors from {span}. These are the employers that posted the most.</p>"
            f'<ol class="jobs">{rows}</ol><h2>This week by area</h2><ul>{catrows}</ul>'
            '<p class="note">Counted from the posting dates on employers\' own job boards. Some boards update the date when an advert is refreshed, '
            "so a few roles may be older. Roles that look unlikely to qualify for sponsorship are left out. Updated every day.</p>")
    d = SITE / "hiring-now"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir()
    (d / "index.html").write_text(page("UK visa sponsors hiring the most this week | Sponsor Scout",
                                       f"The licensed UK visa sponsors that posted the most new roles from {span}, updated daily.",
                                       f"{BASE}hiring-now/", body, 1))
    return f"{BASE}hiring-now/"


def main() -> int:
    data = json.loads((SITE / "data" / "jobs.json").read_text())
    try:
        ins = json.loads((SITE / "data" / "insights.json").read_text())
    except Exception:
        ins = {"meta": {}, "co": {}}
    regd = reg_date(data.get("register", ""))
    rules = data.get("payrules") or {}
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
        body, desc, ld = company_body(name, slug, jobs, rec, ins.get("meta", {}), regd, rules)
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
    co_link = {nm: sl for nm, sl, _ in index}
    vis = [j for js in groups.values() for j in js]
    extra = build_listings(vis, rules, co_link, regd)
    extra.append(build_hiring_now(vis, co_link, data.get("generated", "")))
    # sitemap
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    urls = [(BASE, "daily"), (BASE + "company/", "daily"), (BASE + "about/", "monthly"), (BASE + "tracker/", "monthly")]
    urls += [(u, "daily") for u in extra]
    urls += [(f"{BASE}company/{s}/", "daily") for _, s, _ in index]
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod><changefreq>{c}</changefreq></url>\n" for u, c in urls)
                                      + "</urlset>\n")
    print(f"Employer pages: {len(index):,}, role and city pages: {len(extra) - 2:,}, sitemap URLs: {len(urls):,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
