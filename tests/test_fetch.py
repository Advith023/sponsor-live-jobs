# Sponsor Scout by Advith Ashok (github.com/Advith023/sponsor-live-jobs). Copyright (c) 2026 Advith Ashok. All rights reserved. Not licensed for reuse; see LICENSE.
"""Offline tests for the scraper: parsing uses response shapes captured from the live platforms."""
import json
import re
import sys
import pytest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_jobs as fj  # noqa: E402
import skills  # noqa: E402


def names(idx):
    return [skills.SKILLS[i][0] for i in idx]


def test_board_from_link():
    cases = {
        "https://job-boards.greenhouse.io/monzo/jobs/8378844": ("greenhouse", "monzo"),
        "https://boards.greenhouse.io/embed/job_board?for=deliveroo": ("greenhouse", "deliveroo"),
        "https://jobs.lever.co/spotify/123": ("lever", "spotify"),
        "https://jobs.eu.lever.co/kpler": ("lever_eu", "kpler"),
        "https://jobs.ashbyhq.com/synthesia": ("ashby", "synthesia"),
        "https://apply.workable.com/acme-ltd/": ("workable", "acme-ltd"),
        "https://bunq.recruitee.com/o/some-role": ("recruitee", "bunq"),
        "https://personio.jobs.personio.de/job/1": ("personio", "personio"),
        "https://acme.teamtailor.com/jobs": ("teamtailor", "acme"),
        "https://acme.breezy.hr/": ("breezy", "acme"),
        "https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite/job/x": ("workday", "https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite"),
        "https://www.example.co.uk/careers": ("jsonld", "https://www.example.co.uk/careers"),
    }
    for url, (ats, tok) in cases.items():
        b = fj.board_from_link(url)
        assert (b["ats"], b["token"]) == (ats, tok), url
    assert fj.board_from_link("not a link") is None


def test_regions():
    assert fj.regions("London / United Kingdom", False) == ["London"]
    assert fj.regions("Cardiff, London or Remote (UK)", False) == ["London", "Wales", "Remote"]
    assert fj.regions("Manchester, England", True) == ["North West", "Remote"]
    assert fj.regions("London / Stockholm", False) == ["London", "Also outside the UK"]
    assert fj.regions("United Kingdom", False) == ["UK (other / unspecified)"]
    assert "Scotland" in fj.regions("Edinburgh", False)


def test_skills_extract():
    t = "Senior Data Analyst. You'll use SQL, Python and R; experience with Power BI and A/B testing. Go-getter attitude."
    got = names(skills.extract(t))
    assert {"SQL", "Python", "R", "Power BI", "A/B testing"} <= set(got)
    assert "Go" not in got


def test_jsonld_parsing():
    html = """<html><script type="application/ld+json">{"@context":"https://schema.org","@graph":[
      {"@type":"JobPosting","title":"Data Engineer","datePosted":"2026-11-01","url":"https://x.co.uk/jobs/1",
       "employmentType":["FULL_TIME"],"description":"<p>Spark and AWS</p>",
       "hiringOrganization":{"name":"X Ltd"},
       "jobLocation":{"address":{"addressLocality":"Leeds","addressCountry":"GB"}}}]}</script></html>"""
    posts = fj._ld_postings(html)
    assert len(posts) == 1
    job, org = fj._ld_to_job(posts[0], "https://x.co.uk/careers")
    assert job["title"] == "Data Engineer" and job["loc"] == "Leeds, GB" and org == "X Ltd"
    assert fj.is_uk(job["loc"]) and "Spark" in job["desc"]


def test_workday_uk_facet():
    facets = [{"facetParameter": "locationMainGroup", "values": [
        {"facetParameter": "locationHierarchy2", "descriptor": "Location Type", "values": [{"descriptor": "Office", "id": "o"}]},
        {"facetParameter": "locationHierarchy1", "descriptor": "Locations", "values": [
            {"descriptor": "Armenia", "id": "a"}, {"descriptor": "United Kingdom", "id": "uk1"}]},
        {"facetParameter": "locations", "descriptor": "Sites", "values": [{"descriptor": "UK, Reading", "id": "s1"}]}]}]
    assert fj._wd_uk_facets(facets) == {"locationHierarchy1": ["uk1"]}


def test_personio_teamtailor_recruitee(monkeypatch):
    personio = """<workzag-jobs><position><id>2885178</id><office>London</office><department>Data</department>
      <name>Analytics Engineer</name><jobDescriptions><jobDescription><name>Skills</name><value>&lt;p&gt;dbt, SQL&lt;/p&gt;</value></jobDescription></jobDescriptions>
      <employmentType>permanent</employmentType><schedule>full-time</schedule><createdAt>2026-11-11T17:43:42+00:00</createdAt></position></workzag-jobs>"""
    rss = """<?xml version="1.0"?><rss version="2.0" xmlns:tt="https://teamtailor.com/locations"><channel><title>Acme</title>
      <item><title>Product Designer</title><description>&lt;p&gt;Figma&lt;/p&gt;</description><pubDate>Wed, 11 Nov 2026 17:34:36 +0100</pubDate>
      <link>https://acme.teamtailor.com/jobs/1-product-designer</link><remoteStatus>hybrid</remoteStatus>
      <tt:locations><tt:location><tt:city>Bristol</tt:city><tt:country>United Kingdom</tt:country></tt:location></tt:locations>
      <tt:department>Design</tt:department></item></channel></rss>"""
    recruitee = {"offers": [{"title": "Fraud Analyst", "careers_url": "https://careers.acme.com/o/fraud", "company_name": "Acme",
                             "published_at": "2026-11-10 07:45:05 UTC", "remote": False, "department": "Risk",
                             "employment_type_code": "fulltime_permanent", "description": "<p>AML and SQL</p>", "requirements": "",
                             "locations": [{"city": "London", "country": "United Kingdom"}]}]}
    monkeypatch.setattr(fj, "safe_text", lambda url: personio if "personio" in url else rss if "rss" in url else None)
    monkeypatch.setattr(fj, "safe_get", lambda url, **kw: recruitee if "recruitee" in url else None)

    p = fj.personio_jobs("acme")
    assert p[0]["title"] == "Analytics Engineer" and p[0]["url"].endswith("/job/2885178") and "dbt" in p[0]["desc"]
    assert fj.personio_probe("acme") is None
    t = fj.teamtailor_jobs("acme")
    assert t[0]["loc"] == "Bristol, United Kingdom" and t[0]["posted"].startswith("2026-11-11T16:34")
    assert fj.teamtailor_probe("acme") == "Acme"
    r = fj.recruitee_jobs("acme")
    assert r[0]["loc"] == "London, United Kingdom" and r[0]["posted"].startswith("2026-11-10T07:45") and "AML" in r[0]["desc"]
    assert fj.recruitee_probe("acme") == "Acme"


def test_skills_export_is_valid_json(tmp_path):
    p = tmp_path / "skills.json"
    skills.export(p)
    data = json.loads(p.read_text())
    assert len(data["skills"]) == len(skills.SKILLS)
    assert all(s.get("ci") or s.get("cs") for s in data["skills"])


def test_experience_parsing():
    assert skills.min_years("You will have 3+ years of experience in SQL") == 3
    assert skills.min_years("Minimum of five years\u2019 experience in a similar role") == 5
    assert skills.min_years("2-4 years commercial experience with Python") == 2
    assert skills.min_years("Experience: 3 to 5 years in analytics") == 3
    assert skills.min_years("We have been in business for 20 years. 3 years experience required") == 3
    assert skills.min_years("A company founded 10 years ago") is None
    assert skills.min_years("experience working with 3 stakeholders") is None
    assert skills.level("Senior Data Analyst") == "Senior"
    assert skills.level("Graduate Analyst") == "Entry"
    assert skills.level("Head of Data") == "Director"
    assert skills.level("Data Analyst") is None


def test_workday_discovery(monkeypatch):
    robots = {"https://barclays.wd3.myworkdayjobs.com/robots.txt":
              "Sitemap: https://barclays.wd3.myworkdayjobs.com/External_Career_Site_Barclays/siteMap.xml\nUser-agent: *\n"}
    monkeypatch.setattr(fj, "safe_text", lambda url: robots.get(url))
    monkeypatch.setattr(fj, "workday_org", lambda url: "2755 Barclays Services Corpor")
    assert fj.workday_tenants("BARCLAYS BANK UK PLC") == ["barclaysbank", "barclays"]
    assert fj.workday_discover("BARCLAYS BANK UK PLC") == {
        "ats": "workday", "token": "https://barclays.wd3.myworkdayjobs.com/External_Career_Site_Barclays", "ok": 1}
    # a different company that happens to share the tenant guess is rejected
    monkeypatch.setattr(fj, "workday_org", lambda url: "Something Else Ltd")
    assert fj.workday_discover("Barclays Bank UK PLC") is None
    assert fj.workday_discover("Unknown Widgets Ltd") is None


def test_match_sponsor_and_sheet_links():
    sp = {fj.norm_name(n): {"name": n} for n in ["SAINSBURYS SUPERMARKETS LIMITED", "Monzo Bank Limited"]}
    assert fj.match_sponsor("Sainsbury\u2019s", sp) == "sainsburys supermarkets"
    assert fj.match_sponsor("Monzo", sp) == "monzo bank"
    assert fj.match_sponsor("Nobody", sp) is None


def test_workday_first_word_needs_rest_of_name():
    assert fj.workday_matches("Baxter Games Newcastle Ltd", "baxter", "Baxter Healthcare Ltd") is False
    assert fj.workday_matches("Barclays Bank UK PLC", "barclays", "2755 Barclays Services Corpor") is True
    assert fj.workday_matches("Boeing Defence UK Limited", "boeing", "Boeing Defence UK Ltd") is True
    assert fj.workday_matches("AVEVA Solutions Limited", "aveva", None) is False


def test_oracle_and_sniffer(monkeypatch):
    sb = "https://hdhe.fa.em3.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX/jobs/preview/400098161/apply/email?mode=location"
    assert fj.board_from_link(sb) == {"ats": "oracle", "token": "https://hdhe.fa.em3.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX"}
    listing = '<a href="/jobs/description/400098161/">Data Analyst</a>'
    job = f'<a class="apply" href="{sb}">Apply</a>'
    pages = {"https://www.example.jobs/jobs/": listing, "https://www.example.jobs/jobs/description/400098161/": job}
    monkeypatch.setattr(fj, "allowed", lambda url: True)
    monkeypatch.setattr(fj, "safe_text", lambda url: pages.get(url))
    assert fj.sniff_board("https://www.example.jobs/jobs/")["ats"] == "oracle"

    facets = {"items": [{"TotalJobsCount": 2, "locationsFacet": [{"Id": 7, "Name": "United Kingdom"}, {"Id": 8, "Name": "LONDON, United Kingdom"}]}]}
    page = {"items": [{"TotalJobsCount": 2, "requisitionList": [
        {"Id": "1", "Title": "Data Analyst", "PrimaryLocation": "LONDON, United Kingdom", "PostedDate": "2026-11-13", "JobFamily": "Data", "WorkplaceType": "Hybrid"},
        {"Id": "2", "Title": "Engineer", "PrimaryLocation": "GLASGOW, LANARKSHIRE, United Kingdom", "PostedDate": "2026-11-12", "WorkplaceType": "Remote"}]}]}
    detail = {"items": [{"ExternalDescriptionStr": "<p>SQL and Python</p>", "ExternalQualificationsStr": "3+ years of experience"}]}
    seen = []

    def fake_get(url, **kw):
        seen.append(url)
        if "Details" in url:
            return detail
        return facets if "facetsList=LOCATIONS" in url else page
    monkeypatch.setattr(fj, "safe_get", fake_get)
    jobs = fj.oracle_jobs("https://hdhe.fa.em3.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX")
    assert [j["title"] for j in jobs] == ["Data Analyst", "Engineer"]
    assert jobs[0]["url"].endswith("/sites/CX/job/1") and jobs[1]["remote"] and "SQL" in jobs[0]["desc"]
    assert any("selectedLocationsFacet=7," in u for u in seen)
    assert fj.oracle_probe("https://hdhe.fa.em3.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX") is None


def test_oracle_without_region_and_closest():
    b = fj.board_from_link("https://jpmc.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001")
    assert b == {"ats": "oracle", "token": "https://jpmc.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001"}
    sp = {fj.norm_name(n): {"name": n} for n in ["J Sainsbury PLC", "Sainsbury's Bank PLC", "Monzo Bank Limited"]}
    assert "J Sainsbury PLC" in fj.closest_sponsors("Sainsbury's Supermarkets", sp)


def test_level_prefers_most_senior_word():
    from skills import level
    assert level("Senior Associate") == "Senior"
    assert level("Associate Director, Finance") == "Director"
    assert level("Lead Graduate Engineer") == "Lead"
    assert level("Graduate Analyst") == "Entry"
    assert level("Data Scientist") is None


def test_report_hides_only_that_job():
    import apply_rules
    rep = [{"u": "https://x.breezy.hr/p/1-sales-associate", "t": "Sales Associate", "c": "Reiss"}]
    assert apply_rules.is_reported({"u": "https://x.breezy.hr/p/1-sales-associate/", "t": "Sales Associate", "c": "Reiss"}, rep)
    assert not apply_rules.is_reported({"u": "https://x.breezy.hr/p/2-sales-associate", "t": "Sales Associate", "c": "Reiss"}, rep)
    no_link = [{"u": "", "t": "Product Owner (12 month FTC)", "c": "Hiscox"}]
    assert apply_rules.is_reported({"u": "a", "t": "Product Owner (12 month FTC)", "c": "Hiscox Underwriting"}, no_link)
    assert not apply_rules.is_reported({"u": "b", "t": "Product Owner", "c": "Apadmi"}, no_link)


def test_signals():
    from signals import flags
    assert "ns" in flags("Analyst", "", "Unfortunately we are unable to offer visa sponsorship for this role.")
    assert "ns" in flags("Analyst", "", "Applicants must have the right to work in the UK without sponsorship.")
    assert "ns" in flags("Analyst", "", "Candidates must not require sponsorship now or in future.")
    assert "ns" not in flags("Analyst", "", "We can offer visa sponsorship for the right candidate.")
    assert "ns" not in flags("Analyst", "", "We do not discriminate. Our sponsor programme is great.")
    assert "pt" in flags("Bar Staff (Part-time)") and "pt" in flags("Bar Staff", "Part-time")
    assert "pt" not in flags("Seasonal Full Time Sales Associate", "")
    assert "tmp" in flags("Christmas Temp - Cloakroom") and "tmp" in flags("Bank Nurse - Leeds")
    assert "tmp" not in flags("Private Bank, Relationship Partner") and "tmp" not in flags("Analyst - 12 month FTC")
    assert "hr" in flags("Barista", "", "Pay: £12.50 per hour") and "hr" not in flags("Locum", "", "£45 per hour")


def test_owner_decisions():
    from apply_rules import decide
    rep = [{"u": "https://a/1", "t": "Bar Staff", "c": "Pub"}]
    j = {"u": "https://a/1", "t": "Bar Staff", "ty": "Part-time"}
    decide(j, rep, {"pt"}); assert j["el"] == "x"           # reported: removed fully
    j = {"u": "https://a/2", "t": "Bar Staff", "ty": "Part-time"}
    decide(j, rep, {"pt"}); assert j["el"] == "u" and j["uw"] == ["pt"]   # Always hide: under the box
    j = {"u": "https://a/3", "t": "Cleaner", "ty": "Part-time", "el": "u"}
    decide(j, rep, {"pt"}); assert j["uw"] == ["pt", "skill"]
    j = {"u": "https://a/4", "t": "Analyst", "ty": "Full-time"}
    decide(j, rep, {"pt"}); assert "el" not in j


def test_insights_match_exact_or_unambiguous_only():
    import insights
    assert insights.norm("Monzo Bank Limited") == insights.norm("Monzo Bank Ltd")
    out = insights.build([{"sp": "Monzo Bank Ltd", "rt": "Worker (A rating)", "town": "London"},
                          {"sp": "Definitely Not A Real Sponsor Ltd", "rt": "Worker (A rating)"}])
    assert out["co"]["Monzo Bank Ltd"]["sw"] == [38, 42]          # FOI2025/12841: 2023, 2024
    assert "sw" not in out["co"]["Definitely Not A Real Sponsor Ltd"]  # no guess when not found
    assert out["meta"]["ref"] == "FOI2025/12841" and out["meta"]["url"].startswith("https://www.whatdotheyknow.com/")


def test_employer_pages_helpers():
    import build_pages as bp
    assert bp.slugify("Marks & Spencer plc") == "marks-and-spencer-plc"
    assert bp.fig("*") == "5 or fewer" and bp.fig(None) == "none recorded" and bp.fig(1515) == "1,515"
    assert bp.reg_date("x/Register_-_2026-12-14.csv") == "14 December 2026"


def test_non_uk_locations_dropped():
    import fetch_jobs as fj
    for loc in ["Sydney, New South Wales, Australia", "Lancaster, Pennsylvania", "Bristol, PA", "Durham, NC",
                "London, Alabama", "North York, Ontario", "New York Office / Cambridge Office / United States"]:
        assert not fj.is_uk(loc), loc
    for loc in ["London", "Cardiff, Wales", "Lancaster, UK", "Johannesburg / UK / Nigeria", "London, Montreal, Singapore",
                "Milton Park / United Kingdom", "Remote - UK"]:
        assert fj.is_uk(loc), loc


def test_pay_parse_and_verdict():
    import pay
    assert pay.parse("£40K – £50K") == [40000, 50000] and pay.verdict([40000, 50000]) == "range"
    assert pay.parse("$344K – $405K") is None
    assert pay.parse("", "We offer a salary of £45,000 - £55,000 per annum plus bonus.") == [45000, 55000]
    assert pay.parse("", "The company raised £20m in funding.") is None
    assert pay.parse("", "Annual bonus of £5,000 a year") is None
    assert pay.verdict([35000, 38000]) == "ne" and pay.verdict([29000, 32000]) == "low" and pay.verdict([50000, 60000]) == "ok"


def test_role_and_city_matching():
    import re
    import build_pages as bp
    sales = dict((s, rx) for s, _, rx in bp.ROLES)["sales"]
    assert re.search(sales, "Enterprise Account Executive", re.I) and not re.search(sales, "Salesforce Developer", re.I)
    lon = re.compile(dict((s, rx) for s, _, rx in bp.CITIES)["london"], re.I)
    assert bp.in_city("London / New York", lon) and not bp.in_city("London, Alabama", lon)





@pytest.mark.parametrize("text, expected", [
    ("Salary: £45k - £55k plus benefits", [45000, 55000]),
    ("£25 an hour", [48800, 48800]),                       # 25 × 37.5 hours × 52 weeks
    ("We pay £18.50 per hour, 37.5 hours a week", [36100, 36100]),
    ("Competitive salary", None),                          # no figure, so no guess
    ("£50,000 - £60,000 + 10% bonus", None),               # no salary wording, so it's skipped on purpose
])
def test_pay_from_advert_text(text, expected):
    import pay
    assert pay.parse("", text) == expected


def test_pay_ignores_other_currencies():
    import pay
    assert pay.parse("$120,000 - $150,000") is None


@pytest.mark.xfail(reason="'Up to £60,000' gives no lower limit, so it shouldn't count as meeting £41,700", strict=True)
def test_up_to_salary_is_not_a_pass():
    import pay
    assert pay.verdict(pay.parse("", "Salary up to £60,000 DOE")) != "ok"


def test_staff_is_only_a_grade_for_technical_roles():
    from skills import level
    assert level("Bar & Waiting Staff") is None
    assert level("Staff Nurse") is None
    assert level("Staff Software Engineer") == "Lead"
    assert level("Staff+ Software Engineer, Privacy") == "Lead"


def test_trade_engineers_are_not_software():
    import fetch_jobs as F
    assert F.categorise("Plumbing and Heating Engineer") == "Engineering (non-software)"
    assert F.categorise("Lead Gas Engineer") == "Engineering (non-software)"
    assert F.categorise("Senior Software Engineer") == "Software Engineering"
    assert F.categorise("Data Engineer") == "Data & Analytics"


def _refresh(monkeypatch, tmp_path, boards, previous, down=(), answers=()):
    """Run the whole refresh offline. Boards on a `down` system return nothing, except tokens in `answers`."""
    paths = {n: tmp_path / f"{n}.json" for n in ("CACHE_PATH", "SEED_PATH", "OUT_PATH", "STATS_PATH", "SKILLS_PATH")}
    for n, p in paths.items():
        monkeypatch.setattr(fj, n, p)
    names = sorted({k for k, _, _ in boards})
    cache = {k: {"checked": fj.NOW.isoformat(), "wd": 1, "boards": []} for k in names}
    for k, ats, empty in boards:
        cache[k]["boards"].append({"ats": ats, "token": f"{ats}-{k}", "ok": 1, **({"empty": empty} if empty else {})})
    paths["CACHE_PATH"].write_text(json.dumps(cache))
    paths["OUT_PATH"].write_text(json.dumps(previous))
    monkeypatch.setattr(fj, "load_sponsors", lambda: (
        {k: {"name": k.title() + " Ltd", "town": "London", "rating": "Worker (A rating)"} for k in names}, "register"))
    monkeypatch.setattr(fj, "load_suggestions", lambda: [])
    monkeypatch.setattr(fj, "load_reports", lambda: [])
    monkeypatch.setattr(fj.eligibility, "refresh", lambda get: {})
    monkeypatch.setattr(fj.eligibility, "load_rules", lambda *a: {})
    monkeypatch.setattr(fj.apply_rules, "load_reported", lambda *a: [])
    monkeypatch.setattr(fj.apply_rules, "load_auto_hide", lambda *a: set())
    monkeypatch.setattr(fj.apply_rules, "load_employers", lambda *a: {})
    monkeypatch.setattr(fj.insights, "write", lambda jobs: None)

    def jobs_for(ats):
        def get(token):
            if ats in down and token not in answers:
                return []
            return [fj._job("Data Analyst", "London, United Kingdom", f"https://x/{token}/new", None)]
        return get
    monkeypatch.setattr(fj, "ATS", {a: (v[0], jobs_for(a), v[2]) for a, v in fj.ATS.items()})
    fj.run()
    return (json.loads(paths["OUT_PATH"].read_text()), json.loads(paths["CACHE_PATH"].read_text()),
            json.loads(paths["STATS_PATH"].read_text()))


def _old(sponsor, src, **kw):
    return {"t": "Data Analyst", "c": sponsor.title(), "sp": sponsor.title() + " Ltd", "src": src, "l": "London",
            "u": f"https://x/{sponsor}/old", "p": None, "r": False, **kw}


def _ago(days):
    return (fj.NOW - fj.timedelta(days=days)).isoformat()


TT = [(f"firm{i}", "teamtailor", 2) for i in range(12)]


def test_silent_job_system_keeps_jobs_and_boards(monkeypatch, tmp_path):
    prev = {"generated": _ago(0.5), "jobs": [_old(k, "Teamtailor") for k, _, _ in TT] + [_old("solo", "Lever")]}
    out, cache, stats = _refresh(monkeypatch, tmp_path, TT + [("solo", "lever", 0)], prev, down={"teamtailor"})
    assert sum(j["src"] == "Teamtailor" for j in out["jobs"]) == 12
    assert [j["u"] for j in out["jobs"] if j["src"] == "Lever"] == ["https://x/lever-solo/new"]  # working system: new jobs only
    assert all(cache[k]["boards"][0]["empty"] == 2 for k, _, _ in TT)  # no third strike, nothing dropped
    assert out["held"] == {"teamtailor": prev["generated"]}
    assert stats["held"]["teamtailor"]["jobs_kept"] == 12


def test_one_reply_does_not_hide_an_outage(monkeypatch, tmp_path):
    prev = {"generated": _ago(0.5), "jobs": [_old(k, "Teamtailor") for k, _, _ in TT]}
    out, _, _ = _refresh(monkeypatch, tmp_path, TT, prev, down={"teamtailor"}, answers={"teamtailor-firm0"})
    urls = {j["u"] for j in out["jobs"]}
    assert len(urls) == 12 and "https://x/teamtailor-firm0/new" in urls and "https://x/firm0/old" not in urls


def test_held_jobs_expire_but_boards_stay(monkeypatch, tmp_path):
    since = _ago(fj.HOLD_DAYS + 1)
    prev = {"generated": _ago(0.5), "held": {"teamtailor": since}, "jobs": [_old(k, "Teamtailor") for k, _, _ in TT]}
    out, cache, _ = _refresh(monkeypatch, tmp_path, TT, prev, down={"teamtailor"})
    assert out["jobs"] == [] and out["held"] == {"teamtailor": since}
    assert all(cache[k]["boards"] for k, _, _ in TT)


def test_recovery_clears_strikes(monkeypatch, tmp_path):
    prev = {"generated": _ago(0.5), "held": {"teamtailor": _ago(1)}, "jobs": [_old(k, "Teamtailor") for k, _, _ in TT]}
    out, cache, _ = _refresh(monkeypatch, tmp_path, TT, prev)
    assert out["held"] == {} and all(j["u"].endswith("/new") for j in out["jobs"]) and len(out["jobs"]) == 12
    assert all("empty" not in cache[k]["boards"][0] for k, _, _ in TT)


def test_single_closed_board_is_still_dropped(monkeypatch, tmp_path):
    prev = {"generated": _ago(0.5), "jobs": [_old("firm0", "Teamtailor")]}
    out, cache, _ = _refresh(monkeypatch, tmp_path, TT, prev, down={"teamtailor"},
                             answers={f"teamtailor-firm{i}" for i in range(1, 12)})
    assert cache["firm0"]["boards"] == [] and "https://x/firm0/old" not in {j["u"] for j in out["jobs"]}


def test_held_jobs_follow_current_hide_rules():
    k, b = "firm0", {"ats": "teamtailor", "token": "t"}
    sponsors = {k: {"name": "Firm0 Ltd"}}
    prev = {"generated": _ago(0.5), "jobs": [
        _old(k, "Teamtailor", el="x"), {**_old(k, "Teamtailor", el="x"), "u": "https://x/2"},
        {**_old(k, "Teamtailor", el="u", uw=["pt"]), "u": "https://x/3"}]}
    jobs, _ = fj.hold_jobs(prev, {"teamtailor"}, [(k, b)], set(), sponsors, {}, [{"u": "https://x/2"}])
    assert [j.get("el") for j in jobs] == [None, "x", None] and not any("uw" in j for j in jobs)


def _pinpoint(*posts):
    return {"data": [{"title": t, "url": f"https://x/{i}", "description": d, "location": {"city": "London"}}
                     for i, (t, d) in enumerate(posts)]}


@pytest.mark.parametrize("marker", [
    "<p>This is a demo environment for testing purposes only. This is not a real job.</p>",
    '<iframe src="https://www.youtube.com/embed/pFxm6fszrpw"></iframe>'])
def test_pinpoint_demo_board_is_skipped_whole(monkeypatch, marker):
    monkeypatch.setattr(fj, "safe_get", lambda *a, **k: _pinpoint(("Head of DEI - UK", marker), ("DevOps Engineer", "Run our cloud")))
    assert fj.pinpoint_jobs("demo") == [] and fj.pinpoint_probe("demo") is False


def test_real_pinpoint_board_and_real_head_of_dei_are_kept(monkeypatch):
    monkeypatch.setattr(fj, "safe_get", lambda *a, **k: _pinpoint(("Head of DEI", "Lead our inclusion work"), ("Architect", "Design")))
    assert [j["title"] for j in fj.pinpoint_jobs("real")] == ["Head of DEI", "Architect"]
    assert fj.pinpoint_probe("real") is None


@pytest.mark.parametrize("text, kept", [("Lorem ipsum dolor sit amet", 0), ("Look after our accounts", 1)])
def test_personio_placeholder_board_is_skipped(monkeypatch, text, kept):
    xml = ("<workzag-jobs><position><id>1</id><name>Analyst</name><office>London</office><jobDescriptions><jobDescription>"
           f"<name>Role</name><value>{text}</value></jobDescription></jobDescriptions></position></workzag-jobs>")
    monkeypatch.setattr(fj, "safe_text", lambda *a, **k: xml)
    assert len(fj.personio_jobs("t")) == kept
    assert fj.personio_probe("t") is (None if kept else False)


def test_only_obvious_test_adverts_match():
    for t in ("Test Job 06", "Test 2", "Test", "Vicki Test vac 2", "Test vacancy for integration 57", "Ami Test Job", "TEST SHQ"):
        assert fj.is_test_title(t), t
    for t in ("Test Engineer", "Flight Test Engineer", "Penetration Tester", "Software Developer in Test", "Test Lead",
              "Head of Testing", "Test Manager", "Test Technician", "Experienced Electrician - with test an inspect"):
        assert not fj.is_test_title(t), t


def test_demo_boards_do_not_trigger_the_outage_safeguard():
    boards = [(f"k{i}", {"ats": "pinpoint", "token": f"t{i}"}) for i in range(633)]
    answered = {(k, "pinpoint", b["token"]) for k, b in boards[:138]}  # 23 Dec data: boards left once demos are skipped
    assert fj.systems_down(boards, answered) == set()


def test_outage_cannot_bring_demo_or_test_adverts_back():
    names = [f"firm{i}" for i in range(100)] + ["real"]
    sponsors = {k: {"name": k.title() + " Ltd"} for k in names}
    jobs = [{**_old(k, "Pinpoint"), "t": "Head of DEI - UK"} for k in names[:100]]
    jobs += [{**_old("firm0", "Pinpoint"), "t": "DevOps Engineer"},
             {**_old("real", "Pinpoint"), "t": "Head of DEI"}, {**_old("real", "Pinpoint"), "t": "Test Job"}]
    boards = [(k, {"ats": "pinpoint", "token": k}) for k in names]
    held, _ = fj.hold_jobs({"generated": _ago(0.5), "jobs": jobs}, {"pinpoint"}, boards, set(), sponsors, {}, [])
    assert [(j["sp"], j["t"]) for j in held] == [("Real Ltd", "Head of DEI")]


def test_employer_rule_moves_only_that_employers_roles():
    import apply_rules
    rules = {"vgroup international": "sea"}
    crew = {"t": "Chief Officer for LNG Carrier", "c": "vGroup International", "sp": "vGroup International", "el": "e"}
    other = {"t": "Chief Officer", "c": "vGroup International Travel", "sp": "vGroup International Travel Ltd", "el": "e"}
    skill = {"t": "Messman", "c": "vGroup International", "sp": "vGroup International", "el": "u"}
    for j in (crew, other, skill):
        apply_rules.decide(j, [], set(), rules)
    assert (crew["el"], crew["uw"]) == ("u", ["sea"])
    assert other["el"] == "e" and "uw" not in other
    assert skill["uw"] == ["sea", "skill"]


def test_every_employer_rule_has_a_reason_label_on_the_site():
    import apply_rules
    app = (fj.ROOT / "site" / "app.js").read_text()
    why = app.split("const WHY = {")[1].split("}")[0]
    assert apply_rules.load_employers()["vgroup international"] == "sea"
    assert all(f"{code}:" in why for code in apply_rules.load_employers().values())


def test_dealt_with_reports_leave_the_review_list(monkeypatch, tmp_path):
    import apply_rules
    done = "Report role: Data Analyst | Firm A | https://x/1"
    new = "Report role: Chef | Firm B | https://x/2"
    rules = tmp_path / "rules.json"
    rules.write_text(json.dumps({"handled": {f"12/8/2026 18:21:59|{done}": {"action": "hide"}}}))
    handled = apply_rules.load_handled(rules)
    monkeypatch.setattr(fj.apply_rules, "load_handled", lambda *a: handled)
    monkeypatch.setattr(fj, "SUGGESTIONS_CSV_URL", "https://private")
    monkeypatch.setattr(fj, "safe_text", lambda *a: f'1/1/2027,"{done}"\n1/1/2027,"{new}"\n')
    assert fj.load_reports() == [("Chef", "Firm B")]


def test_employers_with_a_rule_stay_out_of_the_review_list():
    def firm(c):
        return ([{"t": "Cleaner", "c": c, "sp": c, "el": "u"} for _ in range(5)]
                + [{"t": "Data Engineer", "c": c, "sp": c, "el": "e"} for _ in range(5)]
                + [{"t": f"{c} Coordinator", "c": c, "sp": c}])
    _, review = fj.eligibility.quality_pass(firm("Alpha") + firm("Beta"), settled={"alpha"})
    assert [r["company"] for r in review] == ["Beta"]


# ---------------------------------------------------------------- failed fetches (one employer's board, not a whole system)

class _Net:
    """Stands in for http_get. `down` tokens raise; everything else answers from `boards` (Recruitee format)."""
    def __init__(self, boards, down=(), error="HTTP Error 503"):
        self.boards, self.down, self.error = boards, set(down), error

    def __call__(self, url, **kw):
        token = url.split("//")[1].split(".")[0]
        if "recruitee" not in url or token not in self.boards:
            return None
        if token in self.down:
            raise RuntimeError(self.error)
        return {"offers": [{"title": t, "careers_url": f"https://x/{token}/{t}", "city": "London", "country": "United Kingdom"}
                           for t in self.boards[token]]}


FIRMS = [f"firm{i}" for i in range(12)]


def _run_net(monkeypatch, tmp_path, net, previous, board=None, seeds=None):
    """A full offline refresh through the real readers. `board` adds fields to firm0's saved board."""
    paths = {n: tmp_path / f"{n}.json" for n in ("CACHE_PATH", "SEED_PATH", "OUT_PATH", "STATS_PATH", "SKILLS_PATH")}
    for n, p in paths.items():
        monkeypatch.setattr(fj, n, p)
    cache = {k: {"checked": fj.NOW.isoformat(), "wd": 1, "boards": [{"ats": "recruitee", "token": k}]} for k in FIRMS}
    cache["firm0"]["boards"][0].update(board or {})
    paths["CACHE_PATH"].write_text(json.dumps(cache))
    paths["OUT_PATH"].write_text(json.dumps(previous))
    paths["SEED_PATH"].write_text(json.dumps(seeds or {}))
    monkeypatch.setattr(fj, "http_get", net)
    monkeypatch.setattr(fj, "load_sponsors", lambda: (
        {k: {"name": k.title(), "town": "London", "rating": "Worker (A rating)"} for k in FIRMS}, "register"))
    monkeypatch.setattr(fj, "load_suggestions", lambda: [])
    monkeypatch.setattr(fj, "load_reports", lambda: [])
    monkeypatch.setattr(fj, "workday_discover", lambda name: None)
    monkeypatch.setattr(fj.eligibility, "refresh", lambda get: {})
    monkeypatch.setattr(fj.eligibility, "load_rules", lambda *a: {})
    monkeypatch.setattr(fj.apply_rules, "load_reported", lambda *a: [])
    monkeypatch.setattr(fj.apply_rules, "load_auto_hide", lambda *a: set())
    monkeypatch.setattr(fj.apply_rules, "load_employers", lambda *a: {})
    monkeypatch.setattr(fj.insights, "write", lambda jobs: None)
    fj.run()
    out, cache, stats = (json.loads(paths[n].read_text()) for n in ("OUT_PATH", "CACHE_PATH", "STATS_PATH"))
    return [j for j in out["jobs"] if j["sp"] == "Firm0"], cache["firm0"]["boards"], stats


def _was(**kw):
    return {"generated": _ago(0.5), "jobs": [dict(_old("firm0", "Recruitee"), sp="Firm0", **kw)]}


LIVE = {k: ["Data Analyst"] for k in FIRMS}


def test_failed_board_keeps_jobs_without_a_strike(monkeypatch, tmp_path):
    prev = _was()
    jobs, boards, stats = _run_net(monkeypatch, tmp_path, _Net(LIVE, down=["firm0"]), prev, {"empty": 2})
    assert [j["u"] for j in jobs] == ["https://x/firm0/old"] and jobs[0]["nr"] == prev["generated"]
    assert boards == [{"ats": "recruitee", "token": "firm0", "empty": 2, "failed": prev["generated"]}]
    assert stats["unreachable"] == [{"sponsor": "Firm0", "source": "Recruitee", "reason": "HTTP Error 503",
                                     "partly": False, "last_worked": prev["generated"], "jobs_kept": 1}]


def test_empty_answer_still_counts_as_a_strike(monkeypatch, tmp_path):
    jobs, boards, stats = _run_net(monkeypatch, tmp_path, _Net({**LIVE, "firm0": []}), _was(), {"empty": 1})
    assert jobs == [] and boards[0]["empty"] == 2 and stats["unreachable"] == []


def test_failed_board_jobs_expire_then_board_is_dropped(monkeypatch, tmp_path):
    net = _Net(LIVE, down=["firm0"])
    since = _ago(fj.HOLD_DAYS + 1)
    jobs, boards, _ = _run_net(monkeypatch, tmp_path, net, _was(nr=since), {"failed": since})
    assert jobs == [] and boards[0]["failed"] == since  # listings gone, still being retried
    # a brief recovery of the date on the board can't extend an old listing
    jobs, _, _ = _run_net(monkeypatch, tmp_path, net, _was(nr=since))
    assert jobs == []
    _, boards, _ = _run_net(monkeypatch, tmp_path, net, _was(), {"failed": _ago(fj.FAIL_DAYS + 1)})
    assert boards == []


def test_recovered_board_is_clean(monkeypatch, tmp_path):
    jobs, boards, _ = _run_net(monkeypatch, tmp_path, _Net(LIVE), _was(nr=_ago(1)), {"failed": _ago(1), "empty": 1})
    assert [j["u"] for j in jobs] == ["https://x/firm0/Data Analyst"] and "nr" not in jobs[0]
    assert boards == [{"ats": "recruitee", "token": "firm0"}]


def test_seeded_board_survives_a_failed_check(monkeypatch, tmp_path):
    seeds = {"Firm0": [{"ats": "recruitee", "token": "firm0"}]}
    jobs, boards, _ = _run_net(monkeypatch, tmp_path, _Net(LIVE, down=["firm0"]), _was(), seeds=seeds)
    assert len(boards) == 1 and boards[0]["token"] == "firm0" and [j["u"] for j in jobs] == ["https://x/firm0/old"]
    jobs, boards, _ = _run_net(monkeypatch, tmp_path, _Net({**LIVE, "firm0": []}), _was(), seeds=seeds)
    assert boards == [] and jobs == []  # it answered with nothing, so the hint is not kept


def test_part_of_a_list_failing_keeps_the_missing_jobs(monkeypatch, tmp_path):
    def pages(url, **kw):
        if "offset=0" in url:
            return {"totalFound": 200, "content": [{"id": "1", "name": "Data Analyst", "location": {"city": "London", "country": "gb"}}]}
        raise RuntimeError("timed out")
    monkeypatch.setattr(fj, "http_get", pages)
    fj.clear_failures()
    assert len(fj.sr_jobs("acme")) == 1 and fj.failures() == ["timed out"]
    b = {"ats": "smartrecruiters", "token": "acme"}
    key, last = ("firm0", "smartrecruiters", "acme"), _ago(0.5)
    since = fj.track_failures([("firm0", b)], {key: "timed out"}, {key}, last)
    assert b["partial"] == last and "failed" not in b
    prev = {"generated": last, "jobs": [_old("firm0", "SmartRecruiters")]}
    held, _ = fj.hold_jobs(prev, set(), [("firm0", b)], {key}, {"firm0": {"name": "Firm0 Ltd"}}, {}, [], since)
    assert [j["u"] for j in held] == ["https://x/firm0/old"]


def test_refused_is_a_failure_but_not_found_is_not(monkeypatch):
    def status(code):
        def boom(*a, **k):
            raise fj.urllib.error.HTTPError("https://x", code, "", {}, None)
        return boom
    for code, failed in ((403, True), (401, True), (404, False), (410, False)):
        monkeypatch.setattr(fj.urllib.request, "urlopen", status(code))
        fj.clear_failures()
        assert fj.safe_get("https://x") is None and bool(fj.failures()) is failed
    monkeypatch.setattr(fj.urllib.request, "urlopen", status(403))
    fj.clear_failures()
    assert fj.safe_get("https://x", note=False) is None and fj.failures() == []


def test_personio_second_address_is_enough(monkeypatch):
    xml = "<workzag-jobs><position><id>1</id><name>Data Analyst</name><office>London</office></position></workzag-jobs>"

    def get(url, **kw):
        if ".de/" in url:
            raise RuntimeError("timed out")
        return xml
    monkeypatch.setattr(fj, "http_get", get)
    fj.clear_failures()
    assert len(fj.personio_jobs("acme")) == 1 and fj.failures() == []


def test_form_responses_link_is_never_public(monkeypatch):
    root = fj.ROOT
    for f in [*(root / "site").rglob("*.js"), *(root / "site").rglob("*.html"), *(root / "docs").glob("*"), root / "README.md"]:
        if f.suffix in (".js", ".html", ".md", ".gs"):
            text = f.read_text()
            assert "spreadsheets/d/" not in text, f
            assert not re.search(r"script\.google\.com/macros/s/\w{20}", text), f
    monkeypatch.setattr(fj, "safe_text", lambda url: pytest.fail("no link, so nothing should be read"))
    monkeypatch.setattr(fj, "SUGGESTIONS_CSV_URL", "")
    assert fj.sheet_rows() == []
    monkeypatch.setattr(fj, "SUGGESTIONS_CSV_URL", "https://private")
    for bad in ("Not allowed", "<html>a, b</html>", None):
        monkeypatch.setattr(fj, "safe_text", lambda url, bad=bad: bad)
        assert fj.sheet_rows() == []


def test_one_blank_location_does_not_lose_the_board(monkeypatch):
    jobs = {"jobs": [{"title": "Engineer", "location": {"name": None}, "absolute_url": "https://x/1"},
                     {"title": "Data Analyst", "location": {"name": "London, UK"}, "absolute_url": "https://x/2"}]}
    monkeypatch.setattr(fj, "safe_get", lambda *a, **k: jobs)
    assert [(j["title"], j["loc"]) for j in fj.gh_jobs("acme")] == [("Engineer", ""), ("Data Analyst", "London, UK")]
    monkeypatch.setattr(fj, "safe_get", lambda *a, **k: [{"name": "Engineer", "url": "https://x/1", "location": {"name": None}}])
    assert fj.breezy_jobs("acme")[0]["loc"] == ""


def test_pages_link_to_their_own_version_of_the_code(tmp_path):
    import stamp_assets
    (tmp_path / "about").mkdir()
    (tmp_path / "app.js").write_text("one")
    (tmp_path / "style.css").write_text("body{}")
    home, about = tmp_path / "index.html", tmp_path / "about" / "index.html"
    other = '<script src="//gc.zgo.at/count.js"></script><script src="https://x.com/a.js"></script><a href="about/">About</a>'
    home.write_text('<script src="app.js"></script>' + other)
    about.write_text('<link rel="stylesheet" href="../style.css"><script src="missing.js"></script>')
    assert stamp_assets.stamp(tmp_path) == 2
    first = home.read_text()
    assert re.search(r'src="app\.js\?v=\w{10}"', first) and first.endswith(other)
    assert re.search(r'href="\.\./style\.css\?v=\w{10}"', about.read_text()) and 'src="missing.js"' in about.read_text()
    stamp_assets.stamp(tmp_path)
    assert home.read_text() == first  # running it twice changes nothing
    (tmp_path / "app.js").write_text("two")
    stamp_assets.stamp(tmp_path)
    assert home.read_text() != first and home.read_text().count("?v=") == 1


def test_old_adverts_go_off_the_main_list():
    import apply_rules
    ago = lambda days: (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    old = {"t": "Data Analyst", "c": "A", "p": ago(800), "el": "e"}
    recent = {"t": "Data Analyst", "c": "A", "p": ago(700), "el": "e"}
    undated = {"t": "Data Analyst", "c": "A", "p": None}
    skill = {"t": "Cleaner", "c": "A", "p": ago(800), "el": "u"}
    for j in (old, recent, undated, skill):
        apply_rules.decide(j, [], set())
    assert (old["el"], old["uw"]) == ("u", ["old"])        # findable, with the reason
    assert recent["el"] == "e" and "uw" not in recent
    assert "el" not in undated                             # no date: we can't tell, so it stays
    assert skill["uw"] == ["old", "skill"]
    assert 'old: "' in (fj.ROOT / "site" / "app.js").read_text().split("const WHY = {")[1].split("}")[0]


def test_https_only_for_checked_sites():
    assert fj.secure("http://www.circleci.com/careers/jobs/1/?gh_jid=1") == "https://www.circleci.com/careers/jobs/1/?gh_jid=1"
    assert fj.secure("http://example.com/jobs/1") == "http://example.com/jobs/1"
    assert fj.secure(None) is None
