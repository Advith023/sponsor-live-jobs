<!-- Sponsor Scout by Advith Ashok (github.com/Advith023/sponsor-live-jobs). Copyright (c) 2026 Advith Ashok. All rights reserved. Not licensed for reuse; see LICENSE. -->
# How Sponsor Scout works

**Sponsor Scout** lists live UK jobs at companies that hold a Home Office licence to sponsor work visas. Every job comes straight from the company's own careers system, checked twice a day.

This guide explains how it works in three layers. Read as far as you need:

1. [The 2-minute version](#1-the-2-minute-version) (no technical knowledge needed)
2. [How the pieces fit together](#2-how-the-pieces-fit-together) (diagrams and a walkthrough)
3. [The technical deep dive](#3-the-technical-deep-dive) (design decisions, data model and code)

Plus: [what makes it different](#4-what-makes-it-different), [results so far](#5-results-so-far), [lessons learnt](#6-lessons-learnt) and a [glossary](#7-glossary).

*Figures are from 15 November 2026: **8,013 live UK jobs at 885 licensed sponsors**, of which 6,888 are shown and 1,125 are hidden as unlikely to qualify for a visa. 29,434 of the 120,259 sponsors on the register have been checked so far. Coverage grows every day.*

![Sponsor Scout home page](images/screen_home.jpg)

---

## 1. The 2-minute version

Imagine you need a job in the UK, and your visa means only certain companies are allowed to hire you. The government keeps a list of those companies, but the list is **120,000 names long** and says nothing about which of them are hiring right now. Job sites are full of adverts that closed weeks ago, or that come from companies that can't sponsor you at all.

Sponsor Scout is like a **robot helper that does the boring checking for you**:

1. **Every morning and afternoon, it reads the government's list** of companies allowed to sponsor visas.
2. **For each company, it goes looking for the company's own jobs page.** Companies use different "job systems" (think of them as different shops with different shelves), so the robot knows how to read 13 kinds of shelf.
3. **It writes down only the jobs that are live right now and in the UK**, with a link straight to the company.
4. **It adds helpful labels to each job**: which part of the UK, what kind of work, which skills it asks for and how many years of experience.
5. **It hides jobs that almost certainly can't be sponsored**, such as shop, catering and cleaning roles, by checking each job title against the government's own list of jobs that qualify for a work visa. Visitors can still choose to see them.
6. **It puts everything on a website** where you can search, filter, check your CV against every job and keep track of what you've applied for.

Nobody has to press a button. The robot runs by itself, for free, and the website updates on its own.

---

## 2. How the pieces fit together

### The big picture

```mermaid
flowchart LR
    REG["Home Office<br/>sponsor register<br/>(120k companies)"] --> PIPE
    subgraph GH["GitHub (free hosting and automation)"]
        PIPE["Refresh robot<br/>scripts/fetch_jobs.py<br/>runs twice a day"]
        DATA[("Job data<br/>jobs.json, stats.json")]
        SITE["Website<br/>GitHub Pages"]
        PIPE --> DATA --> SITE
    end
    ATS["Company job systems<br/>Greenhouse, Workday, Oracle,<br/>Lever, Ashby and 8 more"] --> PIPE
    SITE --> USER(("Job seeker"))
    USER -.->|"suggest a company,<br/>feedback (anonymous)"| FORM["Google Form<br/>+ Sheet"]
    FORM -.->|"read on every refresh"| PIPE
    OWNER(("Owner")) -->|"control centre"| GH
```

There are only four moving parts:

| Part | What it is | Where it lives |
|---|---|---|
| **Refresh robot** | A Python program that finds companies' job boards and reads their jobs | `scripts/fetch_jobs.py`, run by GitHub Actions |
| **Job data** | Two small files the robot writes: the jobs and some statistics | `site/data/` |
| **Website** | Plain HTML, CSS and JavaScript. No server, no database | `site/`, hosted on GitHub Pages |
| **Control centre** | A private page for the owner to run refreshes, review suggestions and edit the site | `site/admin/` |

### What happens on every refresh

```mermaid
sequenceDiagram
    autonumber
    participant GA as GitHub Actions
    participant HO as Home Office register
    participant ATS as Job systems
    participant Repo as Repository
    participant Pages as Website
    GA->>GA: Run the tests (stop if anything is broken)
    GA->>HO: Download the latest sponsor register (CSV)
    GA->>ATS: Look for job boards for up to 8,000 new sponsors
    GA->>ATS: Fetch live jobs from every known board
    GA->>HO: Read the eligible occupation tables and the shortage list (GOV.UK)
    GA->>GA: Keep UK jobs only, tag region, category, skills, experience
    GA->>GA: Visa fit check and quality check (see section 3)
    GA->>Repo: Save jobs.json and stats.json
    GA->>Pages: Publish the website
```

It runs at **05:17 and 13:43 UTC** every day (UK time in winter). Each run takes up to about two hours and costs nothing.

### Mapping: how each job system is read

Every company uses a hiring system (called an ATS, applicant tracking system). Each one publishes its jobs differently, so the robot has a small "reader" for each.

| Job system | How the robot finds it | How it reads jobs | Typical users |
|---|---|---|---|
| Greenhouse | Guesses a board name from the company name and checks it | Public JSON job board | Tech and fintech |
| Lever (UK and EU) | Same | Public postings API | Scale-ups |
| Ashby | Same | Public job board API | Start-ups |
| Workable | Same | Public widget API | Small and mid-size firms |
| SmartRecruiters | Same | Public postings API, filtered to the UK | Large employers |
| Recruitee | Same | Public offers API | European firms |
| Personio | Same | Public XML feed | European firms |
| Breezy | Same | Public JSON feed | Small firms |
| Teamtailor | Same | Public RSS feed | Nordic and UK firms |
| Pinpoint | Same | Public postings JSON | UK firms |
| BambooHR | Same | Public careers list | Small firms |
| **Workday** | Reads Workday's public `robots.txt`, which lists each company's career site, then checks the hiring company's name matches | Public job search API with the UK location filter | Banks, large corporates |
| **Oracle Recruiting** | From a link, or found by the careers-page sniffer | Public candidate API with the UK location filter | Banks, retailers |
| Any careers page | From a link | Reads schema.org `JobPosting` data that sites publish for Google Jobs | Everyone else |

### How a company gets found

```mermaid
flowchart TD
    A["Sponsor on the register<br/>e.g. 'Monzo Bank Limited'"] --> B["Clean the name<br/>'monzo bank'"]
    B --> C["Guess board names<br/>monzobank, monzo-bank, monzo"]
    C --> D{"Does a job board<br/>exist on any of<br/>11 systems?"}
    D -->|yes| E{"Does the board's company<br/>name match the sponsor?"}
    E -->|yes| F["Save the board"]
    E -->|no| X["Ignore (wrong company)"]
    D -->|no| W{"Workday site listed<br/>for that name?"}
    W -->|"yes, name matches"| F
    W -->|no| R["Recheck in 90 days"]
    S["Visitor or owner<br/>suggests a careers link"] --> SN["Sniffer: which system<br/>sits behind this page?"]
    SN --> F
```

### The website

The website is a single page that loads the job data and does everything else **in the visitor's browser**.

- **Search and filters**: keyword, location, how recent, remote only, UK region, job system and category. Every search can be shared as a link.
- **CV matcher**: the visitor uploads a CV (PDF, Word or text). It is read on their own device and never uploaded. The site finds the skills and years of experience on it and scores every job.
- **Application tracker**: "+ Track" on any job saves it to a personal tracker, again stored only on that device. On a computer, the CV and cover letter used for each application can be saved into a folder of the visitor's choice.
- **Visa fit**: roles that are unlikely to qualify for a Skilled Worker visa are hidden by default. A tick box ("Include roles unlikely to qualify") shows them again with an "Unlikely to qualify" tag, and shortage list roles carry a "Shortage list role" tag. Adverts first posted over two years ago sit under the same tick box, tagged with their age. A short note links to the Home Office list. No occupation codes are shown.
- **Report this role**: every job card has a small link. Two taps send an anonymous report to the owner's Google Form; each device can report a role once.
- **Suggestions and feedback**: anonymous, through a Google Form. No names, no emails, no login.
- **Visit counts**: GoatCounter counts visits and a few actions (apply clicks, CV matches, tracks, reports) with no cookies and no personal data. Only the owner can see the dashboard.

![CV matcher with match scores](images/screen_cv_match.jpg)

![Application tracker, pre-filled from a job](images/screen_tracker.jpg)

### The control centre

A private page where the owner signs in with their own GitHub key. It talks straight to GitHub, so there is still no server.

```mermaid
flowchart LR
    O(("Owner")) --> CC["Control centre<br/>/admin"]
    CC -->|"start or stop a refresh"| ACT["GitHub Actions"]
    CC -->|"approve or reject suggestions,<br/>add companies"| SEED["data/seed_boards.json"]
    CC -->|"edit wording, colour, links"| CFG["site/config.js"]
    CC -->|"hide or keep job titles,<br/>act on reported roles"| RULES["data/title_rules.json"]
    RULES --> ACT
    CC -->|"read"| FORM["Google Sheet<br/>(suggestions, feedback, ratings,<br/>role reports)"]
    SEED --> ACT
    CFG --> PAGES["Website updates in about a minute"]
```

**Quality check panel** (in the control centre):

| Part | What it does | Buttons |
|---|---|---|
| **Check a role** | Paste a job title or a job link. It shows every live match and whether it's shown, hidden, or about to change at the next refresh | Hide title, Keep title |
| **Reported by visitors** | Every "Report this role" tap, newest first, read straight from the form's sheet within a few minutes | Hide (edit the title in the box first if needed), Ignore, then Undo |
| **Titles the checks weren't sure about** | Titles at store and catering employers that weren't recognised, plus the ones the employer check hid automatically | Hide, Keep |
| **Your rules** | Everything you've decided | Undo |

Every decision is saved to `data/title_rules.json` in the repository and applies from the next refresh. "Hide" hides every job whose title ends in that wording; "Keep" stops it ever being hidden. Hiding a note under *Feedback from visitors* only tidies that list on your device and does not change the site.

![Control centre overview](images/screen_control_centre.jpg)

---

## 3. The technical deep dive

### Design principles

1. **No server, no database, no cost.** Everything runs on GitHub Actions and GitHub Pages. The data is two JSON files. That keeps it free, fast and hard to break.
2. **Only verifiable claims.** A job is shown only if it is live on the employer's own system today and the employer is on the register. The site says "holds a sponsor licence", never "will sponsor you".
3. **Privacy by design.** CVs and application records never leave the visitor's device. Suggestions and feedback are anonymous, so no personal data is collected.
4. **Fail safe.** Every network call can fail without breaking the run. A board that answers with no jobs three times in a row is dropped. A board that can't be reached is not treated as empty: its last jobs stay for up to 3 days, labelled "Not refreshed since" with the date, and it is retried for 14 days. Tests run before every refresh.
5. **Be a good citizen.** Public endpoints only, a clear user agent, `robots.txt` respected on ordinary websites, and polite request rates.

### The data model

`site/data/jobs.json` holds one compact record per job. Short keys keep the file small enough to load quickly on a phone.

| Key | Meaning | Example |
|---|---|---|
| `t` | Job title | "Senior Data Analyst" |
| `c` | Company name, tidied from the register | "Monzo Bank" |
| `sp` | Sponsor name on the register | "Monzo Bank Limited" |
| `l` | Location text | "London / United Kingdom" |
| `u` | Apply link (company's own site) | `https://...` |
| `p` | Date posted | "2026-11-12T09:00:00+00:00" |
| `r` | Remote-friendly | `true` |
| `src` | Job system | "Greenhouse" |
| `cat` | Category | "Data & Analytics" |
| `rg` | UK regions | `["London", "Remote"]` |
| `k` | Skills found in the description (indices into `skills.json`) | `[0, 1, 5]` |
| `y` | Minimum years of experience asked | `3` |
| `lv` | Seniority from the title | "Senior" |
| `el` | Visa fit label: `e` eligible, `s` shortage list, `u` unlikely to qualify (hidden by default). Missing means no confident match | `"u"` |

`stats.json` holds the totals, jobs per system, and the result for every company the owner or visitors added (matched to the register or not, how many jobs it produced, and the closest register names if it didn't match).

### Matching companies to the register

The hardest problem is names. The register says "SAINSBURYS SUPERMARKETS LIMITED" or "J Sainsbury Plc"; a job board says "Sainsbury's". The pipeline:

1. **Normalises** names: lower case, removes legal suffixes (Ltd, PLC, LLP), punctuation and words like "UK" and "Group".
2. **Tries exact, prefix and trading-name ("T/A") matches**, then a version with spaces and apostrophes removed.
3. **Checks the other way too**: a board's own company name must overlap with the sponsor's name, so "Monzo" on Greenhouse can't be attached to an unrelated "Monzo Builders".
4. **For Workday guesses based on the first word only**, every other distinctive word of the sponsor's name must appear in the employer name. This rule was added after a real mistake: "Baxter Games Newcastle" had been matched to the Workday site of Baxter, the healthcare company. A one-off re-check then removed 24 of 61 Workday matches that failed the stricter test.
5. **When a suggestion doesn't match**, the closest register names are listed in the control centre so the owner can fix it by hand. That is how "Sainsbury's" was traced to "J Sainsbury Plc", which added 352 jobs.

### Discovery at scale

- 120,259 sponsors cannot all be checked in one run, so each run probes up to **8,000 new sponsors**, likeliest first (tech, finance and London-area names), within a **100-minute budget**.
- Results are cached in `data/ats_cache.json`. Sponsors with a board are re-fetched on every run. Sponsors without one are re-checked after 90 days.
- Requests run in parallel (32 workers) with retries and timeouts.

### Two tricks worth knowing

**Workday's robots.txt.** Workday career sites have unguessable names such as `External_Career_Site_Barclays`. But every Workday tenant publishes a `robots.txt` that lists its career sites, and unknown tenants return an error. So the robot can test a company-name guess on the 9 common Workday hosts cheaply, then confirm the hiring company's name from one job before accepting it.

**The careers-page sniffer.** Many big companies wrap their real hiring system in their own branded website. The sniffer reads the careers page, and if needed a few of its job pages, looking for the fingerprints of known systems in links and code. Sainsbury's own careers site, for example, sends applicants to an Oracle Recruiting system; once that was spotted, all 352 of its UK jobs could be read through Oracle's public API.

### Tagging every job

| Tag | How it is worked out |
|---|---|
| **UK only** | Location text checked against UK place names and country codes, with "false friends" excluded (Birmingham, Alabama; Perth, Australia) |
| **Region** | 10 regions from a list of cities and counties, plus Remote |
| **Category** | Rules on the job title and department |
| **Skills** | A vocabulary of 164 skills with aliases (for example "PySpark" counts as Spark), matched as whole words in the description. Short or ambiguous terms such as "R" and "Go" are only matched when written as the skill, so "go-getter" doesn't count as the Go language |
| **Experience** | Phrases such as "3+ years of experience", "minimum of five years" and "experience: 3 to 5 years" in the description, ignoring company history ("founded 10 years ago") |
| **Seniority** | Words in the title: Graduate, Junior, Senior, Lead, Head of |
| **Visa fit** | The end of the title (the part that names the role) is matched against the official example job titles in the Home Office occupation tables, plus a curated list of common job-board titles. Roles in the not eligible table, or below the skill level and not on the Temporary Shortage List, are marked unlikely and hidden by default. Only exact official titles can hide a job; vague single words such as "Engineer" never do. The tables are read from GOV.UK each run and the last good copy is kept if the page changes |
| **Quality check** | Two automatic checks after the title match: adverts that only quote pay clearly below any Skilled Worker level are hidden, and at employers whose recognised roles are mostly store or catering jobs, unrecognised front-line titles are hidden too. Titles it isn't sure about go to a review list in the control centre, where one click hides or keeps that title for good |

### The CV matcher

```mermaid
flowchart LR
    CV["CV file<br/>(PDF, Word, text)"] --> READ["Read in the browser<br/>pdf.js / mammoth"]
    READ --> SK["Skills found<br/>(same 164-skill vocabulary)"]
    READ --> YRS["Years of experience<br/>(job dates, overlaps merged,<br/>education skipped)"]
    SK --> SCORE["Score each job"]
    YRS --> SCORE
    JOB["Job tags<br/>skills, title, years asked"] --> SCORE
    SCORE --> OUT["Match %, skills you have,<br/>skills not on your CV,<br/>experience fit"]
```

- **Score** = 75% share of the job's listed skills found on the CV + 25% of the job title's words found on the CV.
- **Generic words** that appear in company boilerplate (communication, leadership) count when the CV has them, but never against the person.
- **Experience** only lowers the score when the CV clearly falls short of what the job asks.
- **Jobs with little detail** are capped below "strong fit", because a title alone isn't enough evidence.
- Every result carries a reminder that this is a keyword match, not a hiring prediction.

### The visa fit check

Licensed sponsors also advertise roles that can't be sponsored on the Skilled Worker route, such as customer assistants, drivers and cleaners. Showing those as "jobs at visa sponsors" would mislead people, so every job goes through four layers. Each layer can only hide a job when it is confident; anything it can't place stays visible.

```mermaid
flowchart TD
    J["Job title and advert"] --> R0{"Owner rule in<br/>title_rules.json?"}
    R0 -->|keep| SHOW["Shown"]
    R0 -->|hide| HIDE["Hidden: unlikely to qualify"]
    R0 -->|none| T{"1. Title match:<br/>end of the title against the<br/>Home Office occupation tables"}
    T -->|eligible table| SHOW
    T -->|"transitional and on the<br/>shortage list"| SL["Shown with<br/>'Shortage list role'"]
    T -->|"not eligible, or below<br/>the skill level"| HIDE
    T -->|no confident match| P{"2. Pay check:<br/>only pay below £15 an hour<br/>or £25,000 a year?"}
    P -->|yes| HIDE
    P -->|no| E{"3. Employer check:<br/>most of the employer's<br/>recognised roles are front-line,<br/>and this title ends in<br/>assistant, operative, crew…?"}
    E -->|yes| HIDE
    E -->|no| SHOW
    HIDE --> Q["4. Owner review:<br/>reports and unsure titles<br/>in the control centre"]
    SHOW --> Q
```

1. **Title match.** On every refresh the robot reads two GOV.UK pages: *Immigration Rules Appendix Skilled Occupations* (eligible, transitional and not eligible tables, each with official example job titles) and the *Temporary Shortage List*. Only the end of a job title is matched, because that is the part that names the role: "Sales Assistant Manager" is a manager, "Customer Assistant" is an assistant. Matches come from the exact official titles plus a curated list of common job-board titles. Single vague words such as "Engineer" or "Consultant" never decide anything. If GOV.UK changes its page layout, the last good copy (`data/occupations.json`) is kept.
2. **Pay check.** If an advert only quotes pay clearly below any Skilled Worker level, the job is hidden. Any higher figure in the advert cancels this.
3. **Employer check.** At employers whose recognised roles are mostly front-line (for example a caterer), an unrecognised title ending in a front-line word is hidden too. Internships don't count towards an employer's profile.
4. **Owner review.** Visitor reports and titles the checks weren't sure about go to the control centre, where one click hides or keeps that title for good.

Occupation codes stay inside `scripts/eligibility.py` and `data/occupations.json`; the website only receives a one-letter label (`e`, `s` or `u`). The site says plainly that this is a guide, not immigration advice, and that the employer decides on sponsorship.

### Testing and quality

- 21 automated tests cover link recognition, region tagging, skills and experience parsing, company matching, Workday and Oracle parsing, the sniffer, reading the GOV.UK occupation tables, title matching, the pay and employer checks, owner rules and visitor reports. Responses and page layouts are recorded from the real systems so the tests run offline.
- The tests run before every refresh. If they fail, the site keeps showing the last good data.
- Each new job system was checked against live employers before going in (for example JPMorgan for Oracle, Barclays for Workday).

### Limits, stated plainly

- Coverage is a sample, not every UK job: 29,434 of 120,259 sponsors have been checked so far, and some companies hire through agencies or don't advertise online.
- Some careers sites can't be read automatically. One large employer only publishes its jobs through a private search service, so it is not included.
- Skills and experience are found by keyword rules. They can miss unusual wording.
- A sponsor licence means the company *can* sponsor. Whether it will for a particular role is the employer's decision.
- The visa fit check works from job titles and any pay in the advert. The employer chooses the occupation code and the salary, so it is a guide, not immigration advice, and anything it can't place stays visible. Visitors can report a role it got wrong.

---

## 4. What makes it different

| | Typical job boards | Sponsor Scout |
|---|---|---|
| Source | Reposts and scraped adverts | The employer's own hiring system, every time |
| Freshness | Often stale | Checked twice a day; closed jobs disappear |
| Sponsorship | Self-declared or unchecked | Every company is on the Home Office register, and roles that can't be sponsored are hidden |
| CV matching | Usually uploads your CV to a server | Runs on your device; nothing is uploaded |
| Tracking | Separate tools | Built in, with the exact CV and cover letter per application |
| Running cost | Servers and databases | Zero: GitHub Actions and Pages |

---

## 5. Results so far

![Jobs by hiring system](images/chart_platforms.png)

![Where the jobs are](images/chart_regions.png)

![Skills asked for in data and analytics roles](images/chart_data_skills.png)

![Experience asked](images/chart_experience.png)

A few findings from the data:

- **Only about 2% of sponsor jobs show a salary.**
- **London dominates**, with remote working the second largest "region".
- **In data and analytics roles**, Python, SQL and machine learning lead, and large language models already appear in about one in five adverts.
- **Where a number is given, the median experience asked is 5 years.**
- **Only a small share of licensed sponsors have live jobs** on systems that can be read at any moment, which is exactly why a live check matters.

---

## 6. Lessons learnt

1. **Start with the data you can trust.** The register and the employers' own systems are the two sources of truth. Everything else is derived and labelled as such.
2. **Names are the hardest part of joining datasets.** Most of the effort went into matching company names safely, and the biggest bug was a name match that was too loose.
3. **Check the shape of real responses before writing a reader.** Every system was tested against a live employer first. Assumptions about formats were wrong more than once.
4. **Find the cheap signal.** Workday's `robots.txt` and the careers-page sniffer turned hard discovery problems into a few cheap requests.
5. **Privacy can be a feature, not a cost.** Doing the CV matching in the browser avoided collecting personal data at all.
6. **Static sites go a long way.** Two JSON files, a scheduled job and a static site do the work that many products build servers for.
7. **Trust is earned job by job.** One shop-floor role listed as a "visa job" undoes a lot of good work, so the visa fit check is built to fail safe (when unsure, show the job) and every miss can be reported and fixed in one click.
8. **Say what you don't know.** Coverage, limits and the meaning of "licensed sponsor" are stated on the site and here.

---

## 7. Glossary

| Term | Meaning |
|---|---|
| **Sponsor licence** | Permission from the Home Office for a company to hire people on certain work visas, such as the Skilled Worker visa |
| **Sponsor register** | The public list of licensed companies, published by the Home Office |
| **ATS** | Applicant tracking system: the software a company uses to post jobs and receive applications |
| **API** | A way for one program to ask another for data, here used to read job lists |
| **JSON** | A simple text format for data, readable by people and programs |
| **GitHub Actions** | GitHub's free service for running programs on a schedule |
| **GitHub Pages** | GitHub's free hosting for static websites |
| **robots.txt** | A file websites publish to tell automated visitors what they may read |
| **schema.org JobPosting** | A standard way for websites to describe a job so search engines can show it |
| **Skilled Worker visa** | The main UK work visa that needs a licensed sponsor and an eligible occupation |
| **Appendix Skilled Occupations** | The Home Office tables of occupations that can or can't be sponsored, with official example job titles |
| **Temporary Shortage List (TSL)** | Occupations below the usual skill level that can still be sponsored for now, with conditions |
| **Fingerprint** | Identifying details deliberately left in data or code to show where it came from |

---

*Sponsor Scout is designed and built by Advith Ashok. Copyright (c) 2026 Advith Ashok. All rights reserved. The code is public to read, not to reuse; see [LICENSE](../LICENSE).*
