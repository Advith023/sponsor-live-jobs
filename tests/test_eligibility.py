# Sponsor Scout by Advith Ashok (github.com/Advith023/sponsor-live-jobs). Copyright (c) 2026 Advith Ashok. All rights reserved. Not licensed for reuse; see LICENSE.
"""Offline tests for the eligibility labels. The HTML below copies the layout
of the gov.uk pages (heading per table, code and name in the first cell,
bulleted example titles, a leading <br> in Table 6 cells)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import eligibility as el  # noqa: E402

APPENDIX = """
<h2 id="table-1-occupations">Table 1: Eligible occupations and going rates</h2>
<table><thead><tr><th>Occupation code</th><th>Examples of related job titles</th><th>Going rate</th></tr></thead>
<tbody>
<tr><td>2134 Programmers and software development professionals</td><td>• Computer games designers<br> • Software developers<br> • Programmers and software development professionals not elsewhere classified</td><td>£49,400</td></tr>
<tr><td>2237 Other registered nursing professionals</td><td>• Nurse<br> • Staff nurse<br> • Team leader (nursing)</td><td>£31,300</td></tr>
<tr><td>2431 Management consultants and business analysts</td><td>• Business analysts and consultants<br> • Risk analysts</td><td>£52,000</td></tr>
</tbody></table>
<h2 id="table-2a-transitional">Table 2a: Transitional occupations</h2>
<table><tbody>
<tr><td>3544 Data analysts</td><td>• Data analysts</td><td>£35,000</td></tr>
<tr><td>1150 Managers and directors in retail and wholesale</td><td>• Managers and directors in retail and wholesale</td><td>£40,000</td></tr>
<tr><td>5434 Chefs</td><td>• Chefs</td><td>£30,000</td></tr>
</tbody></table>
<h2 id="table-4-pay">Table 4: Pay scales</h2>
<table><tbody><tr><td>1111 Not an occupation table</td><td>• Ignore me</td></tr></tbody></table>
<h2 id="table-6-ineligible">Table 6: Occupations not eligible</h2>
<table><tbody>
<tr><td>7111 Sales and retail assistants</td><td>
<br>• Retail assistant<br> • Sales assistant<br> • Shop assistant</td></tr>
<tr><td>8214 Delivery drivers and couriers</td><td>
<br>• Delivery driver<br> • Van driver<br> • Courier-driver</td></tr>
<tr><td>8120 Metal working machine operatives</td><td>
<br>• Engineer (nos)<br> • Machinist (metal trades)</td></tr>
<tr><td>9223 Cleaners and domestics</td><td>
<br>• Cleaner<br> • Domestic</td></tr>
</tbody></table>
"""

TSL = """
<table><thead><tr><th>Occupation code</th><th>Occupation</th><th>Going rate</th></tr></thead>
<tbody>
<tr><th scope="row">1243</th><td>Managers in logistics</td><td>£44,900</td></tr>
<tr><th scope="row">3544</th><td>Data analysts</td><td>£35,000</td></tr>
</tbody></table>
"""


def data():
    return {"occupations": el.parse_appendix(APPENDIX), "tsl": el.parse_tsl(TSL)}


def test_parse_tables():
    d = data()
    occ = d["occupations"]
    assert set(occ) == {"2134", "2237", "2431", "3544", "1150", "5434", "7111", "8214", "8120", "9223"}
    assert occ["2134"]["g"] == ["eligible"] and "Software developers" in occ["2134"]["t"]
    assert occ["7111"]["g"] == ["not_eligible"] and occ["7111"]["t"][0] == "Retail assistant"
    assert occ["3544"]["n"] == "Data analysts"
    assert d["tsl"] == ["1243", "3544"]


def test_labels():
    idx = el.build_index(data())
    cases = {
        "Senior Software Developer": "e",
        "Software Engineer II - Payments": "e",
        "Registered Nurse - Nights": "e",
        "Business Analyst": "e",
        "Data Analyst (12 month FTC)": "s",
        "Customer Assistant": "u",
        "Sainsbury's - Customer Assistant - Camden": "u",
        "Retail Assistant, Part Time": "u",
        "Delivery Driver": "u",
        "Chef de Partie": "u",
        "Sous Chef": "u",
        "Cleaner": "u",
        "Picker / Packer": "u",
        "Store Manager": "u",
        "Graduate Software Engineering Apprentice": "u",
        "Summer Internship 2026": "u",
        "Engineer": None,                # too vague on its own
        "Domestic Gas Engineer": None,
        "Sales Assistant Manager": None, # role is a manager, not an assistant
        "Head of Customer Assistants Programme": None,
        "Software Developer in Test": "e",
        "Front-End Engineer": "e",
        "Nursery Nurse": "u",
        "Food Service Worker": "u",
        "Beauty Expert": "u",
        "Chief Information Security Officer (CISO)": "e",
        # Stray roles found in the 22 Dec 2026 health check
        "Live-in Care Assistant": "u",          # "in" used to cut the title to "live"
        "Female Live-in Carer - Reading": "u",
        "Care Assistant Evenings and Weekends": "u",
        "Care Assistant Mental Health": "u",
        "Housing Support Worker x 2": "u",
        "Relief Security Officer 36 hour Relief": "u",
        "Waiting Staff With Experience": "u",
        "General Operative": "u",
        "Supply Nursery Educator": "u",
        "Care Assistant Manager": None,         # a manager, even with the role named first
    }
    for title, want in cases.items():
        assert el.classify(title, idx)[0] == want, title


def test_codes_never_in_labels():
    idx = el.build_index(data())
    assert set(idx.values()) <= {"e", "s", "u"}


def test_refresh_keeps_old_on_bad_page(tmp_path):
    p = tmp_path / "occ.json"
    p.write_text('{"occupations": {"2134": {"n": "x", "t": [], "g": ["eligible"]}}, "tsl": []}')
    out = el.refresh(lambda url, as_json=False: "<html>changed layout</html>", p)
    assert "2134" in out["occupations"]


def test_no_data_means_no_labels():
    assert el.classify("Customer Assistant", el.build_index({})) == (None, None)


def test_pay_check():
    assert el.pay_too_low("Pay: £12.60 per hour, flexible shifts", "")
    assert el.pay_too_low("", "£11.44 an hour")
    assert not el.pay_too_low("£45,000 per annum", "")
    assert not el.pay_too_low("£12.60 per hour rising to £48k", "")   # any higher figure cancels it
    assert not el.pay_too_low("No pay given", "")


def test_owner_rules_and_employer_profile(tmp_path):
    p = tmp_path / "rules.json"
    p.write_text('{"hide": ["Team Captain"], "show": ["Customer Assistant"]}')
    idx = el.apply_rules(el.build_index(data()), el.load_rules(p))
    assert el.classify("Senior Team Captain", idx)[0] == "u"
    assert el.classify("Customer Assistant", idx) == (None, "kept by owner")
    jobs = [{"t": "Cleaner", "sp": "Shop Ltd", "c": "Shop", "el": "u"} for _ in range(10)]
    jobs += [{"t": "Floor Supervisor", "sp": "Shop Ltd", "c": "Shop"}, {"t": "Analyst", "sp": "Shop Ltd", "c": "Shop"}]
    hidden, review = el.quality_pass(jobs)
    assert hidden == 1 and jobs[10]["el"] == "u" and "el" not in jobs[11]
    assert any(r["phrase"] == "analyst" and not r["auto"] for r in review)


def test_reported_roles_top_the_queue():
    jobs = [{"t": "Analyst", "sp": "X", "c": "X"}]
    _, review = el.quality_pass(jobs, reports=[("Beauty Expert - Stroud", "J Sainsbury"), ("Beauty Expert", "J Sainsbury")])
    assert review[0]["phrase"] == "beauty expert" and review[0]["reported"] == 2


def test_team_leader_follows_the_employer():
    pub = [{"t": "Bar Staff", "sp": "Pub Ltd", "c": "Pub", "el": "u"} for _ in range(10)]
    pub.append({"t": "Team Leader", "sp": "Pub Ltd", "c": "Pub"})
    tech = [{"t": "Software Engineer", "sp": "Tech Ltd", "c": "Tech", "el": "e"} for _ in range(10)]
    tech.append({"t": "Design Team Leader", "sp": "Tech Ltd", "c": "Tech"})
    el.quality_pass(pub + tech)
    assert pub[-1].get("el") == "u"
    assert tech[-1].get("el") is None


def test_sales_associate_follows_the_employer():
    def job(t, c):
        return {"t": t, "c": c, "sp": c}
    chain = [job("Sales Associate", "Shop Chain") for _ in range(5)] + [job("Sales Associate - Temporary", "Shop Chain")]
    firm = [job("Institutional Sales Associate, Crypto", "Finance Firm"), job("Sales Associate", "Finance Firm")]
    el.quality_pass(chain + firm)
    assert all(j.get("el") == "u" for j in chain)
    assert not any(j.get("el") for j in firm)


def test_site_card_and_careangel_titles_are_below_skill_level():
    index = el.build_index(el.load())
    assert el.classify("Labourer CSCS", index)[0] == "u"
    assert el.classify("Live In CareAngel - Haywards Heath", index)[0] == "u"


# ---- the shortage list changes on 1 January 2027 (HC 791)
from datetime import date  # noqa: E402

DEC, JAN = date(2026, 12, 31), date(2027, 1, 1)
OLD_TSL = sorted(el.TSL_LEFT | {"3112", "3113", "3114", "3116", "3120", "3133", "3512", "3544", "5213", "5214", "5223",
                                "5235", "5241", "5242", "5249", "5315", "5319", "5322", "5323", "5330"})


def test_shortage_list_sizes():
    assert (len(OLD_TSL), len(el.TSL_LEFT), len(set(el.TSL_2027))) == (52, 32, 28)
    assert not el.TSL_LEFT & set(el.TSL_2027)


def test_2027_list_takes_over_on_1_january_only():
    assert el.current_tsl(OLD_TSL, DEC) == OLD_TSL
    assert el.current_tsl(OLD_TSL, JAN) == el.TSL_2027
    newer = [c for c in el.TSL_2027 if c != "8113"] + ["1243"]
    assert el.current_tsl(newer, JAN) == sorted(newer)     # a newer list on GOV.UK always wins


def test_labels_before_and_after_1_january():
    d = {**el.load(), "tsl": OLD_TSL}
    before, after = el.build_index(d, DEC), el.build_index(d, JAN)
    for title, b, a in [("Data Analyst", "s", "s"), ("Recruiter", "s", "u"), ("Carpenter", "u", "s"),
                        ("Overhead Line Worker", "s", "s"), ("Fence Erector", "s", "u"), ("Software Engineer", "e", "e")]:
        assert (el.classify(title, before)[0], el.classify(title, after)[0]) == (b, a), title


def test_refresh_accepts_a_28_code_list(tmp_path, monkeypatch):
    occ = {str(c): {"n": "x", "t": [], "g": ["eligible" if c < 1200 else "not_eligible"]} for c in range(1000, 1400)}
    monkeypatch.setattr(el, "parse_appendix", lambda h: occ)
    monkeypatch.setattr(el, "parse_tsl", lambda h: sorted(el.TSL_2027))
    out = el.refresh(lambda url, as_json=False: "page", tmp_path / "occ.json")
    assert out["tsl"] == sorted(el.TSL_2027)
