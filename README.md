# Sponsor Scout

> **New here?** Read **[How Sponsor Scout works](docs/HOW_IT_WORKS.md)**: a guide from the simple version to the technical deep dive, with diagrams, screenshots and charts.

**Live UK jobs at companies that can sponsor visas, taken straight from each company's careers page.**

LinkedIn and other job boards are full of reposted or "ghost" jobs that are already closed when you click Apply. Sponsor Scout only shows roles that are **live right now on the employer's own job board or careers site**, and only at employers on the **Home Office register of licensed Skilled Worker sponsors**.

What the site states, and nothing more:
> The role is live on the company's site and the company holds a Skilled Worker sponsor licence. Sponsorship for a specific role is the employer's decision, so ask the recruiter.

It is **not immigration advice**. It links to gov.uk for eligibility.

---

## How it works

```
gov.uk sponsor register (CSV, daily)
        │  Skilled Worker sponsors only
        ▼
Discovery: find each sponsor's public job board  ──► data/ats_cache.json
        │  by name: Greenhouse · Lever · Ashby · Workable · SmartRecruiters ·
        │           Recruitee · Personio · Breezy · Teamtailor · Pinpoint · BambooHR · Workday
        │  by link: + Oracle Recruiting Cloud; ordinary careers pages are "sniffed" to find the system behind them
        │  by link: all of the above + Workday + any careers page with
        │           schema.org JobPosting data (seed file, GitHub suggestions, CSV)
        ▼
Fetch live roles → keep UK locations → categorise → UK region → skills from description
        ▼
site/data/jobs.json  ──►  static site on GitHub Pages
```

- **`scripts/fetch_jobs.py`**: the whole data pipeline, written in Python using only the standard library.
  - Downloads the latest sponsor register from gov.uk.
  - Tries likely board names for each sponsor and checks the company name where the job board reports it.
  - Probes a rotating batch of sponsors each day (`DISCOVERY_BATCH`, default 8,000; likeliest tech, finance and London-area sponsors first), caching the results, so coverage grows daily. Sponsors with no board found are rechecked after 90 days.
  - Keeps only UK-based roles and de-duplicates them by apply link.
  - Tags each role with UK regions (`rg`) and skills found in its description (`k`, indices into `site/data/skills.json`). Descriptions themselves aren't stored.
  - Stops probing new sponsors after `DISCOVERY_MINUTES` (default 100) so the daily run always finishes.
  - Respects `robots.txt` on ordinary careers sites and fetches them slowly.
- **`scripts/skills.py`**: the skills vocabulary (~160 skills with aliases), used for job descriptions and exported for CV matching so both sides match the same way.
- **`data/seed_boards.json`**: hints of the form `"Sponsor name": [{"url": "https://..."}]` (or `{"ats": ..., "token": ...}`). Any job-board or careers link works; the platform is detected from the link.
- **Suggestions**: the site's "Missing a company?" box posts to a Google Form (no login for visitors) once its pre-filled link is saved in the control centre; each refresh reads the form's responses sheet (published as CSV, `suggestionsCsvUrl` in `site/config.js`). Until then it falls back to a pre-filled GitHub issue (label `board-suggestion`), which needs a GitHub account. Rejected links are kept in `data/seed_boards.json` → `_rejected` and skipped. Companies not on the sponsor register are skipped and listed in `stats.json` → `suggestions_unmatched`.
- **`site/`**: the website, in plain HTML, CSS and JS with no build step.
  - Search, location, "posted within", remote-only, UK region, job board and category chips, and sort.
  - **CV matcher** (`site/match.js`): reads a PDF, Word or pasted CV **in the browser only** (never uploaded or stored), finds skills and scores each job by keyword overlap with its description plus job-title words. Shows the %, the skills found and missing, and a caution that it's a keyword match, not a hiring prediction. Title-only matches are capped below "strong".
  - **Experience:** estimates years from the job dates on the CV (education lines are skipped, overlapping jobs are merged, a "6+ years of experience" line is used if there are no dates). The person can correct the number. Each job's minimum (`y`, e.g. "3+ years") is read from its description during the refresh, or a typical level is used from the title (`lv`: Entry, Senior, Lead, Director). The score only drops when the CV clearly falls short.
  - **"+ Track"** on every job opens the application tracker with the role pre-filled (and the match % as the fit score).
- **`site/admin/`**: the owner's control centre (not linked from the site, hidden from search engines). Sign in with a fine-grained GitHub token limited to this repo (Actions, Contents and Issues: read and write); the token stays in the browser and only goes to GitHub. From there you can see live stats and job counts per source, run a refresh (quick, medium or full) and watch or stop runs, change the site's wording, colour and links (**Site settings**, saved to `site/config.js`), approve or reject visitor suggestions (approving adds the company to `data/seed_boards.json` and closes the issue), and add or remove companies yourself. `stats.json` → `seeds` shows, per added company, whether it matched the sponsor register and how many UK jobs it produced.
- **`site/tracker/`**: the application tracker (originally Career Pipeline). Records live in the browser's local storage; JSON export/import for backups.
  - Each role can hold the exact CV and cover letter sent. In Chrome/Edge on a computer you can pick a folder: files are saved to `<folder>/<Company - Role>/<original name>`, so every application keeps its own copy without renaming. Elsewhere (phones, Safari, Firefox) files stay in the browser's own storage. Nothing is uploaded.
  - The current search is saved in the page link, so it can be shared.
  - Light and dark mode, and works on mobile.
- **`site/config.js`**: site settings. Paste a form endpoint into `alertFormAction` to turn on email job alerts, and a link into `featureContactUrl` to turn on "Feature a role".
- **`.github/workflows/update.yml`**: runs every day at 05:17 UTC, commits the new data and deploys the site to GitHub Pages. It can also be run by hand from the Actions tab.

## Run locally

```bash
python3 scripts/fetch_jobs.py          # needs internet; DISCOVERY_BATCH=200 for a quick run
python3 -m http.server -d site 8000    # open http://localhost:8000
```

## Monetisation (planned)

1. **Now:** free listings, email-alert sign-up and a "Feature a role" button.
2. **Next:**
   - Paid featured slots for employers and recruiters
   - A paid weekly digest of sponsored roles matched to a subscriber's profile
   - Affiliate links (CV and interview tools)
3. **Guardrail:** the site must never tell users whether they qualify for a visa, because that is regulated immigration advice in the UK.

## Known limits

- Workday sites are found from the company name by reading each Workday host's robots.txt (which lists the company's career sites) and checking the hiring company's name; a 20-minute catch-up each run covers sponsors checked before this existed. In-house careers sites still need a suggested link. Taleo, iCIMS and SuccessFactors aren't supported yet.
- A full discovery pass of all ~120k sponsors takes several weeks of daily runs (about 6,000 sponsors fit in the 100-minute budget).
- The CV match is keyword-based. Years of experience are a rough estimate from CV dates and can be wrong for unusual layouts, which is why people can edit the number.
- Board discovery is name-based. It could occasionally link a sponsor to the wrong company with the same name; the UK-location filter and company-name checks reduce this.
- Salary only appears where the job board publishes it.
- The visa fit check reads job titles only. It does not check salary, and the employer chooses the occupation code, so it is a guide rather than advice. Titles it cannot place confidently stay visible.

## Progress log

| Date | Work |
|---|---|
| 2026-12-22 | **Title hide rules fixed.** Six "Always hide" title rules added while handling reports ("data analyst", "product owner", "strategy analyst", "data and strategy analyst", "ai associate", "ai operation associate") were hiding every role with that title, about 70 genuine roles, against the rule that a report hides only that exact job. Removed. The six reported jobs stay hidden through their own entries in `hide_jobs`. |
| 2026-12-22 | **Stray roles health check.** About 160 care, nursery, labouring and hospitality roles were showing in the main list. Causes in `scripts/eligibility.py`: "Live-in Care Assistant" was cut at "in" and read as "live"; titles with detail after the role ("Care Assistant Evenings and Weekends", "Housing Support Worker x 2") weren't matched because only the end of a title was checked. Fixes: "live-in" kept as one word, more trailing words ignored (x, waking, relief, hours, experience, agency), a role named first now counts for below-skill phrases of two or more words unless the rest names another role ("Care Assistant Manager" stays), and new phrases (care professional, nursery educator, general, production and factory operative, labourer, waiting staff, support representative). These roles move to "Include roles unlikely to qualify", not removed. `scripts/skills.py`: "Staff" now only means Lead for technical grades, so 333 "Bar & Waiting Staff" roles lose the Lead tag and "Staff Nurse" isn't Lead. `fetch_jobs.py`: trade and physical engineers (plumbing, heating, gas, heat pump, electrical, mechanical, field service) now sit under Engineering (non-software) instead of Software Engineering (about 230 roles). Checked and left alone: CareTech and Greene King were already mostly hidden (83 of 99, 952 of 1,000); the register town (e.g. Uxbridge) is the sponsor's licence address by design; same-title roles at Faculty are separate adverts and are already grouped as "N openings like this". Takes effect on the next refresh; tests added. |
| 2026-12-15 | **Pay check, role and city pages, Hiring now.** `scripts/pay.py` reads advertised pay from the salary field, or from the advert text only where it reads as a salary (bonus, equity, commission, OTE and allowances ignored; hourly pay counted at 37.5 hours a week), stored as `pay: [low, high]` in £ a year, with the rules in `payrules` (£41,700 general, £33,400 new entrant, since 22 July 2025, linked to GOV.UK). Job cards show the result (meets the minimum, top of range meets it, new entrant rate only, or below), the insights panel explains it and says the occupation's going rate can be higher, and a **Pay** filter shows roles whose advertised pay reaches £41,700. Only 289 jobs carry a salary field today; advert text is read from the next refresh. `scripts/build_pages.py` now also writes **role and city pages** at `/visa-sponsorship-jobs/` (25 roles, 25 cities, role + city pairs with at least 5 roles; 116 pages today, each linking to employer pages) and **`/hiring-now/`**, the sponsors posting the most roles in the last 7 days. Both are rebuilt in every deploy, git-ignored, and in the sitemap (1,864 URLs). Linked from the home header, FAQ and footer. |
| 2026-12-14 | **UK-only check.** The location filter let through 392 roles with no UK location: "New South Wales" matched "Wales", and US places sharing UK names (Lancaster PA, Bristol PA, Durham NC, London Alabama, North York Ontario) matched UK cities. `is_uk` now checks each part against foreign countries, US, Canadian and Australian states, US state codes and big foreign cities, reads city lists like "London, Montreal, Singapore" item by item, and drops twin names such as Cambridge next to "United States" when no UK place is given. Removed from today's data straight away; tests added. Roles open in the UK and elsewhere stay, tagged with a new **Also outside the UK** region chip (806 today). Headline now "UK visa sponsorship jobs, live from licensed sponsors". Insights spot check: 25 random employers matched the FOI spreadsheet exactly for 2023 and 2024; all 15 loose name matches are only Ltd/Limited spelling differences. |
| 2026-12-14 | **Get found on Google.** Employer pages: `scripts/build_pages.py` runs in the deploy job (not committed, `site/company/` is git-ignored) and writes a page for every employer with a live role (1,760 today) at `/company/<name>/`: "Does X sponsor UK visas?", licence and rating from the register, 2023 and 2024 certificate figures from FOI2025/12841 with sources linked, neutral disclaimer, and its live roles (newest 200, apply links go to the employer's site). Plus an A to Z index at `/company/` and a full `sitemap.xml` with last-updated dates (1,764 URLs). Quick wins: home title now "Visa sponsorship jobs in the UK \| Sponsor Scout"; social preview image `site/og.png` (1200x630) on every page; tracker meta description and canonical; a short FAQ on the home page with FAQ schema; Employers links in the header and footer. |
| 2026-12-14 | **Sponsorship insights** button on every job. Shows, each with its source linked: the licence as listed on the GOV.UK register (name, town, rating; a B rating gets a neutral pointer to GOV.UK guidance), and Skilled Worker certificates of sponsorship assigned in 2023 and 2024 from the Home Office response to FOI2025/12841 (22 Dec 2025, published on WhatDoTheyKnow), with internal transfers shown separately. Counts of 5 or fewer appear as "5 or fewer" (Home Office withholds them). Names match exactly or by an unambiguous normalised name only; otherwise "No published figures found" (1,385 of 1,825 employers matched). Neutral one-line summary, disclaimer and a correction route. Data: `data/foi/` (source files), `scripts/build_foi.py` → `data/foi_cos.json`; `scripts/insights.py` writes `site/data/insights.json` on every refresh. The FOI2026/03173 "2025" file was not used: its totals (about 1.03m) look multi-year, not calendar 2025. |
| 2026-12-07 | New look: cream `#F3EBD7` replaces the green header, rust `#7A3500` for text on it and for buttons and accents (site, tracker, control centre, `config.js` brandColor). Logo mark as `site/logo.svg` (also the favicon). New About page (`site/about/`) linked from the header, footer and sitemap. |
| 2026-12-07 | Health check fixes. Site: the same role posted several times (same title, company and location; 504 cases, 708 extra cards) now shows once with "N openings like this". Share text changed from "visa sponsorship available" to "a licensed UK visa sponsor" so it doesn't over-promise. Control centre: repeat reports of the same job are grouped into one row ("Reported N times") and Hide/Ignore/Undo apply to all of them; dealt-with reports for jobs that have since closed are folded behind a "Show older reports" button. Removed 2 duplicate entries from `hide_jobs`. |
| 2026-12-07 | Tracker made easier to use. One **+ Add a role** button: paste the job advert (default) and the page reads it on the device, no AI needed: role title, company (labels, "Company · Location" lines, known sponsors, "About X"), location (UK places), salary (£ amounts), closing date (UK formats, year assumed), sponsorship sentences (sets "Not offered" if the advert refuses sponsorship) and requirement bullets. An optional job link fills title, company and location straight from Sponsor Scout's own data when we list it. AI chat prompt kept under "Prefer an AI chat?"; replies in that format are detected automatically. Added a 3-step "How it works" strip, short Tips, and a "Have you applied yet?" question on new roles. |
| 2026-12-07 | Application tracker simplified for visitors. Stages are now Saved, Applied, Interview, Offer, Rejected, Withdrawn; the form has about 12 fields (role, application, sponsorship, notes) plus 3 optional research notes (sponsor register check, key requirements, questions for the recruiter). Removed: approval and receipt steps, blockers, discipline list, fit score input, compare view and the rules that blocked saving. "Paste record" became **Fill with AI**: copy a ready-made prompt into any AI chat with the job advert, paste the reply back and the form fills in (tolerant of bold, bullets and extra text). Existing records are migrated automatically (old fields kept in storage). CV match % from "+ Track" shows on the role. |
| 2026-11-24 | Workflow reliability. Deploy now retries twice (after 1 and 3 minutes) when GitHub Pages can't find the just-uploaded site files, which failed both scheduled deploys on 24 Nov even though the job refresh itself worked. Commits from the refresh and hide-rules jobs now retry the push up to 5 times, so several quick control centre clicks no longer fail with "cannot lock ref". "Cancelled" hide runs are expected: GitHub drops queued ones and the last run applies every rule. |
| 2026-11-21 | Two kinds of hide. **Always hide** warning signs (part-time, seasonal/casual/freelance, says it can't sponsor, low hourly pay) move jobs off the main list to "Include roles unlikely to qualify" (`el: "u"`, reason codes in `uw`); once ticked, reason filters (Below skill level, Part-time, Seasonal, casual or freelance and so on) let visitors show only, say, part-time roles, and each card says why it's there. **Reported** jobs and single **Hide**s are removed completely (`el: "x"`). Turning Always hide off or undoing a report applies within about 2 minutes. First run: 13,106 jobs on the main list, 3,076 under the box (1,810 skill level, 1,185 part-time, 130 seasonal/casual/freelance), 6 removed. |
| 2026-11-21 | Jobs the owner hides (visitor reports, a single Hide, or a warning sign set to Always hide) are now removed completely (`el: "x"`) and never appear, not even with "Include roles unlikely to qualify" ticked. That box now only reveals visa-fit hides (`el: "u"`: titles below the skill level, low advertised pay, front-line store roles, Quality check title rules). First run: 1,272 jobs removed, 1,810 left under the box. |
| 2026-11-21 | "Needs a look" panel in the control centre: live roles with warning signs they probably can't be sponsored, each with why it matters and a suggested fix. Signs (`scripts/signals.py`, stored as `f` on each job): advert says it can't sponsor (read from descriptions), seasonal/casual/freelance, part-time (can only be sponsored if yearly pay still reaches £41,700), and hourly pay too low for full-time. Per job **Hide** (that job only) or per sign **Always hide** (saved as `auto_hide` in `data/title_rules.json`, applied within about 2 minutes and on every refresh, can be turned off). First check: 628 part-time roles live (428 at Greene King) and 30 seasonal, casual or freelance. Nothing is hidden until the owner chooses. |
| 2026-11-17 | Plain-English search: people can type a sentence like "data analyst jobs in London" or "solicitor jobs in Leeds". Filler words are dropped, a known UK place at the end (or after "in"/"near") becomes the location, "remote" turns on remote-only, plurals work, and everyday names map to job titles (lawyer finds solicitor, legal counsel, paralegal; developer finds engineer; HR, admin, teacher, nurse and others). Titles and company names are searched first, so "data scientist" no longer matches "Data" in a department name. A line under the search box says how the search was read. |
| 2026-11-17 | Rule: a reported role hides that exact job only (matched by its apply link), never other jobs with a similar title. The 6 existing reports were moved to `hide_jobs` in `data/title_rules.json`, the broad title rules they had created were removed, and 21 genuine roles those rules had hidden (mostly Product Owner jobs) were restored. The Quality check panel's own "Hide title" still works on title wording. |
| 2026-11-17 | Control centre Hide made reliable and fast. Before: a Hide only reached the site at the next twice-daily refresh, buttons gave no feedback, and a second click within a minute could fail silently because the browser reused a cached copy of the rules. Now: a Hide triggers a short job (`scripts/apply_rules.py`) that hides matching jobs and redeploys in about 2 minutes; buttons show "Working…", confirm when saved and show an error if not; file reads skip the cache. Keep and Undo still take effect at the next refresh. |
| 2026-11-17 | Level tags fixed: titles are now checked from most senior down, so "Senior Associate" is tagged Senior and "Associate Director" Director, not Entry. Affects 233 of 12,476 current jobs; corrected on the next refresh. Test added. Commit history rewritten so every commit is authored by Advith Ashok. |
| 2026-11-17 | Experience level filter: segmented buttons (Any / Entry level / Experienced) in the sidebar, using the existing `lv` field. Shows level tags on job cards. URL-shareable (`?lv=entry`). Refresh button with 30s rate limit. Sponsor coverage audit: 1,314 companies scraped out of ~123k A-rated sponsors on the register; most missing are small businesses without public ATS boards, so the gap is expected. Parked: identifying large employers with public boards that we're missing. |
| 2026-11-16 | Renamed SponsorLive to Sponsor Scout (another brand, sponsorlive.be, owned the old name in search). Display name changed everywhere; the repo name, URL, storage keys and GoatCounter code were kept so nothing already shared or saved breaks. |
| 2026-11-15 | "Report this role" link on every job card (two taps, anonymous, via the Google Form). Control centre Quality check panel now has: a search box to paste any job title or link and see if it's shown or hidden; visitor reports listed within minutes with Hide, Ignore and Undo; and the review list of unsure titles. All decisions save to `data/title_rules.json`. Anonymous visit counts added with GoatCounter (private dashboard). Guide updated with a full section on the visa fit check. |
| 2026-11-15 | Automatic quality check on every refresh: adverts that only quote pay clearly below any Skilled Worker level (under £15 an hour or £25,000 a year) are hidden; at employers whose recognised roles are mostly store or catering jobs, unrecognised front-line titles (assistant, operative, crew, supervisor and similar) are hidden too. A Quality check panel in the control centre lists the titles it wasn't sure about, with Hide and Keep buttons that save to `data/title_rules.json`. Also hid more catering, store and events titles found in a manual sweep. |
| 2026-11-13 | Visa fit check: every job title is matched against the Home Office occupation tables (Appendix Skilled Occupations and the Temporary Shortage List), read from GOV.UK on each refresh. Roles below the skill level, such as customer assistants, drivers and cleaners, are hidden by default with a toggle to show them; shortage list roles get a note. Only exact official titles or curated phrases at the end of a title can hide a job, and occupation codes are never published. First pass: 765 of 5,520 jobs hidden, 1,425 matched eligible, 94 shortage list. |
| 2026-11-13 | Added docs/HOW_IT_WORKS.md: layered guide (simple, walkthrough, deep dive) with Mermaid diagrams, screenshots and charts from live data. |
| 2026-11-13 | Oracle live: 614 JPMorgan UK jobs. Sainsbury's is on the register as J Sainsbury Plc (found via the closest-names feature) and is now seeded under that name. Total 5,095 jobs from 514 sponsors. |
| 2026-11-13 | Added Oracle Recruiting Cloud (public candidate API, UK location filter, descriptions for skills) and a careers-page sniffer that spots the hiring system behind a company's own site (found Sainsbury's runs on Oracle). Seeded Sainsbury's and JPMorgan. Suggestions that don't match the register now list the closest register names in the control centre. SLB not added: its job list is only available through a private search service. |
| 2026-11-13 | First run with Workday: 3,528 jobs from 366 sponsors (12,736 checked). Stricter Workday name check after a wrong match (Baxter Games matched to Baxter healthcare); existing Workday boards are re-checked once. Added a second daily refresh at 13:43 UTC because GitHub skipped the 05:17 schedule. |
| 2026-11-12 | Ownership marks: copyright notice at the top of every code file, author tags on every page, and an owner field in the published data. Star rating added to the feedback box. |
| 2026-11-12 | Suggestions stay listed after approve or reject, with Undo. Sheet links published as a web page are converted to CSV automatically. Company names now match the register ignoring apostrophes and spaces (Sainsbury's). Noted: Sainsbury's careers site has no standard job data, so it may show 0 jobs. |
| 2026-11-12 | Anonymous feedback button on the site (via the same Google Form, no names or emails); feedback list and quick links in the control centre. |
| 2026-11-12 | Suggestions can go through a Google Form so visitors don't need GitHub; approve or reject them in the control centre. Noted: SLB's careers site loads jobs from a private search service, so it can't be read yet. |
| 2026-11-12 | Workday companies are now found automatically (e.g. Barclays), with a name check to avoid wrong matches. |
| 2026-11-12 | Added a job board filter. Site wording, colour and links now live in `site/config.js` and can be edited from the control centre. Refresh runs now rebase before pushing so they never lose results. |
| 2026-11-12 | Added the admin control centre at /admin: stats, run or stop refreshes, approve or reject suggestions, manage added companies. |
| 2026-11-12 | Added years-of-experience matching (CV estimate the person can edit, job minimums from descriptions, seniority from titles). Added an all-rights-reserved LICENSE. Removed long dashes from site text. |
| 2026-11-12 | First run with the new sources (1,500 sponsors probed): 623 UK jobs from 52 sponsors, up from 267 from 10. Every platform returned jobs; 581 of 623 jobs have skills from their description. |
| 2026-11-12 | Added six more job platforms (Recruitee, Personio, Breezy, Teamtailor, Pinpoint, BambooHR), Workday and general careers-page reading via links; "Missing a company?" suggestions; UK region filter; skills tagging; in-browser CV matcher; application tracker with save-to-folder for CVs and cover letters; tests run before each refresh. |
| 2026-11-12 | Fixed repo links and workflow commit email to the Advith023 account. |
| 2026-11-12 | Went live at https://advith023.github.io/sponsor-live-jobs/. First run: 267 roles from 10 sponsors (1,500 of 120,259 sponsors checked). Discovery now does the likeliest sponsors first, with a batch of 8,000 a day. |
| 2026-11-12 | First version: gov.uk register parser; five job-board integrations (Greenhouse, Lever (US and EU), Ashby, Workable, SmartRecruiters); UK location filter; categories; daily GitHub Action; GitHub Pages site with search and filters; slots for alert sign-up and featured roles. |

**Next steps**
- Watch the first runs and tune the discovery batch size and match rules.
- Collect company suggestions to add Workday and in-house careers sites.
- Other countries' sponsor lists (US H-1B data, Netherlands IND register, Canada LMIA list, Ireland permits): on hold until the UK baseline is strong.
- Set up the alert form provider and a custom domain.
- Add "report wrong match" and job-closed feedback.
- Sponsorship history under the hood (after the 17 Nov launch): certificates per year and route per employer from the Home Office migration transparency data. Show years separately, display small numbers as "<5", only on confident name matches, and label it a guide, not a promise.

---

Sponsor data: [Register of licensed sponsors: workers](https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers). Contains public sector information licensed under the Open Government Licence v3.0.

© Advith Ashok. All rights reserved, see [LICENSE](LICENSE).
