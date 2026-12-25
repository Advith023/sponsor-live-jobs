// Sponsor Scout by Advith Ashok (github.com/Advith023/sponsor-live-jobs). Copyright (c) 2026 Advith Ashok. All rights reserved. Not licensed for reuse; see LICENSE.
// Sponsor Scout control centre. Talks straight to the GitHub API with the owner's own token.
// The token stays in this browser (localStorage or sessionStorage) and is only ever sent to api.github.com.
(() => {
  const REPO = "Advith023/sponsor-live-jobs";
  const API = "https://api.github.com/repos/" + REPO;
  const SEED_PATH = "data/seed_boards.json";
  const KEY = "sponsorlive-admin-token";
  const $ = (id) => document.getElementById(id);
  let token = localStorage.getItem(KEY) || sessionStorage.getItem(KEY) || "";
  let stats = null, seedFile = null, pollTimer = null;

  // ---------- helpers
  async function gh(path, opts = {}) {
    const r = await fetch(path.startsWith("http") ? path : API + path, {
      cache: "no-store",  // GitHub lets browsers cache file reads for 60s; a stale copy makes the next save fail
      ...opts,
      headers: { Authorization: "Bearer " + token, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
        ...(opts.body ? { "Content-Type": "application/json" } : {}) },
    });
    if (r.status === 401) { signOut("Your token was rejected or has expired. Please sign in again."); throw new Error("Unauthorised"); }
    if (!r.ok) {
      let msg = r.status + "";
      try { msg = (await r.json()).message || msg; } catch {}
      throw new Error(r.status === 403 || r.status === 404 ? `GitHub said no (${msg}). Check the token has Actions, Contents and Issues set to Read and write.` : msg);
    }
    return r.status === 204 ? null : r.json();
  }
  const b64decode = (b64) => new TextDecoder().decode(Uint8Array.from(atob(b64.replace(/\s/g, "")), (c) => c.charCodeAt(0)));
  const b64encode = (str) => { let bin = ""; new TextEncoder().encode(str).forEach((b) => (bin += String.fromCharCode(b))); return btoa(bin); };
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
  const tag = (text, cls) => el("span", text, "tag " + cls);
  // Buttons show "Working…" while their action runs and report errors instead of failing silently
  const btn = (text, onClick, cls) => {
    const b = el("button", text, cls); b.type = "button";
    b.onclick = async (ev) => {
      if (b.disabled) return;
      const r = onClick(ev);
      if (!(r instanceof Promise)) return;
      b.disabled = true; b.textContent = "Working…";
      try { await r; } catch (e) { alert("That didn't save: " + e.message + "\nPlease try again."); }
      finally { b.disabled = false; b.textContent = text; }
    };
    return b;
  };
  const toast = (msg) => {
    let t = document.getElementById("toast");
    if (!t) { t = el("div"); t.id = "toast"; t.setAttribute("role", "status"); document.body.append(t); }
    t.textContent = msg; t.hidden = false; clearTimeout(t._h); t._h = setTimeout(() => (t.hidden = true), 6000);
  };
  const fmt = (n) => (n ?? 0).toLocaleString("en-GB");
  const when = (iso) => new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  const row = (cells) => { const tr = document.createElement("tr"); cells.forEach((c) => { const td = document.createElement("td"); c instanceof Node ? td.append(c) : (td.textContent = c ?? ""); tr.append(td); }); return tr; };

  const PLATFORMS = [
    ["Workday", /\.wd\d+\.myworkdayjobs\.com/i], ["Oracle", /oraclecloud\.com\/hcmUI/i], ["Greenhouse", /greenhouse\.io/i], ["Lever", /lever\.co/i], ["Ashby", /ashbyhq\.com/i],
    ["Workable", /workable\.com/i], ["SmartRecruiters", /smartrecruiters\.com/i], ["Recruitee", /recruitee\.com/i],
    ["Personio", /jobs\.personio\./i], ["Breezy", /breezy\.hr/i], ["Teamtailor", /teamtailor\.com/i], ["Pinpoint", /pinpointhq\.com/i],
    ["BambooHR", /bamboohr\.com/i],
  ];
  const platformOf = (url) => (PLATFORMS.find(([, rx]) => rx.test(url)) || ["Company careers site"])[0];
  const ATS_NAMES = { greenhouse: "Greenhouse", lever: "Lever", lever_eu: "Lever", ashby: "Ashby", workable: "Workable", smartrecruiters: "SmartRecruiters",
    recruitee: "Recruitee", personio: "Personio", breezy: "Breezy", teamtailor: "Teamtailor", pinpoint: "Pinpoint", bamboohr: "BambooHR", workday: "Workday", oracle: "Oracle", jsonld: "Careers site" };

  function refreshStatus(name) {
    const s = stats && stats.seeds && stats.seeds[name];
    if (!s) return tag("Waiting for next refresh", "warn");
    if (!s.sponsor) {
      const near = (stats.suggestions_closest || {})[name] || [];
      const wrap = el("span");
      wrap.append(tag("Not on sponsor register", "bad"));
      if (near.length) wrap.append(el("div", "Closest register names: " + near.join(", ") + ". Re-add it under one of these if it's the same company.", "muted small"));
      return wrap;
    }
    return s.jobs ? tag(fmt(s.jobs) + " UK jobs", "ok") : tag("Sponsor, 0 UK jobs found", "warn");
  }

  // ---------- sign in / out
  function signOut(msg) {
    token = ""; localStorage.removeItem(KEY); sessionStorage.removeItem(KEY);
    clearInterval(pollTimer);
    $("app").hidden = true; $("signout").hidden = true; $("login").hidden = false;
    $("loginMsg").textContent = msg || "";
  }
  $("signout").onclick = () => signOut("Signed out.");
  $("loginForm").onsubmit = async (e) => {
    e.preventDefault();
    token = $("token").value.trim();
    $("loginMsg").textContent = "Checking…";
    try {
      const repo = await gh("");
      if (!repo.permissions || !repo.permissions.push) throw new Error("This token can't make changes to " + REPO + ".");
      ($("remember").checked ? localStorage : sessionStorage).setItem(KEY, token);
      $("token").value = ""; $("loginMsg").textContent = "";
      start();
    } catch (err) { if (token) $("loginMsg").textContent = err.message; }
  };

  // ---------- overview
  async function loadStats() {
    const f = await gh("/contents/site/data/stats.json?ref=main");
    stats = JSON.parse(b64decode(f.content));
    const box = $("stats"); box.replaceChildren();
    [["Live UK jobs", fmt(stats.jobs)], ["Companies with jobs", fmt(stats.companies)], ["Job boards found", fmt(stats.boards)],
     ["Sponsors checked", fmt(stats.sponsors_checked) + " of " + fmt(stats.sponsors)], ["Last refresh", when(stats.generated)]]
      .forEach(([label, v]) => { const d = el("div", null, "stat"); d.append(el("b", v), el("span", label)); box.append(d); });
    const src = $("sources"); src.replaceChildren();
    Object.entries(stats.sources || {}).sort((a, b) => b[1] - a[1]).forEach(([k, v]) => src.append(el("span", `${k}: ${fmt(v)}`, "chip")));
    const fit = stats.eligibility;
    if (fit) src.append(el("span", `Visa fit: ${fmt(fit.eligible)} eligible, ${fmt(fit.shortage_list)} shortage list, ${fmt(fit.unlikely)} hidden as unlikely, ${fmt(fit.unlabelled)} unlabelled`, "chip"));
  }

  // ---------- quality check (data/title_rules.json)
  const RULES_PATH = "data/title_rules.json";
  let rulesFile = null;
  async function readRules() {
    try {
      const f = await gh(`/contents/${RULES_PATH}?ref=main`);
      rulesFile = { sha: f.sha, data: JSON.parse(b64decode(f.content)) };
    } catch { rulesFile = { sha: undefined, data: { hide: [], show: [] } }; }
    rulesFile.data.hide = rulesFile.data.hide || []; rulesFile.data.show = rulesFile.data.show || [];
    rulesFile.data.handled = rulesFile.data.handled || {};
    rulesFile.data.hide_jobs = rulesFile.data.hide_jobs || [];
    return rulesFile.data;
  }
  async function writeRules(message) {
    const text = JSON.stringify(rulesFile.data, null, 1) + "\n";
    const r = await gh(`/contents/${RULES_PATH}`, { method: "PUT", body: JSON.stringify({ message, content: b64encode(text), branch: "main", ...(rulesFile.sha ? { sha: rulesFile.sha } : {}) }) });
    rulesFile.sha = r.content.sha;
  }
  async function decide(phrase, action) {
    if (!phrase) return alert("Type the title first.");
    const d = await readRules();
    d.hide = d.hide.filter((x) => x !== phrase); d.show = d.show.filter((x) => x !== phrase);
    if (action === "hide") d.hide.push(phrase);
    if (action === "show") d.show.push(phrase);
    await writeRules(`${action === "hide" ? "Hide" : action === "show" ? "Keep" : "Clear rule for"} "${phrase}"`);
    toast(action === "hide" ? `Saved. Jobs ending "${phrase}" leave the site in about 2 minutes.` : "Saved. This takes effect at the next refresh.");
    await loadQuality();
  }
  // ---------- hiding: one job, or a title at every company
  const loadJobs = async () => jobsCache || (jobsCache = (await (await fetch("../data/jobs.json", { cache: "no-store" })).json()).jobs || []);
  // A title as words, one list per part. Close to _segments() and tokens() in scripts/eligibility.py.
  const words = (s) => (s || "").toLowerCase().replace(/[\u2019']/g, "").replace(/&/g, " and ").replace(/\blive[- ]in\b/g, "livein").match(/[a-z0-9]+/g) || [];
  const single = (w) => (w.length > 3 && w.endsWith("ies") ? w.slice(0, -3) + "y" : w.length > 3 && /s$/.test(w) && !/(ss|us|is)$/.test(w) ? w.slice(0, -1) : w);
  const titleParts = (t) => (t || "").replace(/\([^)]*\)|\[[^\]]*\]/g, " ").split(/\s[-\u2013\u2014|]\s|[|,:;/]|\s[-\u2013\u2014]|[-\u2013\u2014]\s/).map((x) => ` ${words(x).map(single).join(" ")} `);
  // Jobs on the main list whose title starts or ends with this wording
  const jobsWithTitle = (jobs, phrase) => {
    const p = ` ${words(phrase).map(single).join(" ")} `;
    return p.trim() ? jobs.filter((j) => j.el !== "u" && j.el !== "x" && titleParts(j.t).some((x) => x.endsWith(p) || x.startsWith(p))) : [];
  };
  // Hides a title everywhere, so say what will go and ask first
  async function hideTitle(phrase) {
    if (!phrase) return alert("Type the title first.");
    const hits = jobsWithTitle(await loadJobs(), phrase);
    const firms = [...new Set(hits.map((j) => j.c))];
    const examples = hits.filter((j, i) => hits.findIndex((o) => o.c === j.c) === i).slice(0, 5).map((j) => `- ${j.t} (${j.c})`).join("\n");
    const what = hits.length
      ? `This hides about ${fmt(hits.length)} ${hits.length === 1 ? "job" : "jobs"} at ${fmt(firms.length)} ${firms.length === 1 ? "company" : "companies"}, including:\n${examples}`
      : "No job on the main list has this title now, but future ones would be hidden.";
    if (!confirm(`Hide "${phrase}" at ALL companies?\n\n${what}\n\nTo hide just one job, press Cancel, search for it under Quality check and choose "Hide this job only".`)) return;
    await decide(phrase, "hide");
  }
  // Hides exactly one job, matched by its apply link
  async function hideOne(j) {
    const r = await readRules();
    const key = "manual|" + j.u;
    if (!r.hide_jobs.some((o) => o.key === key)) r.hide_jobs.push({ u: j.u, t: j.t, c: j.c, key });
    await writeRules(`Hide role "${j.t}" at ${j.c}`);
    j.el = "x"; toast("Saved. This job leaves the site in about 2 minutes.");
  }
  async function unhideOne(o) {
    const r = await readRules();
    r.hide_jobs = r.hide_jobs.filter((x) => x.key !== o.key);
    await writeRules(`Undo hiding role "${o.t}" at ${o.c}`);
    jobsCache = null; toast("Undone. The job is back on the site in about 2 minutes, if it's still open.");
    await loadQuality();
  }
  // The part of a job title that names the role: "Beauty Expert - Stroud" -> "Beauty Expert"
  const titlePhrase = (t, company) => {
    const segs = (t || "").replace(/\([^)]*\)|\[[^\]]*\]/g, " ").split(/\s[-\u2013\u2014|]\s|[|,:;]|\s[-\u2013\u2014]|[-\u2013\u2014]\s/).map((x) => x.split("/")[0].trim()).filter(Boolean);
    const co = (company || "").toLowerCase().split(/\s+/)[company && /^j$/i.test(company.split(/\s+/)[0]) ? 1 : 0] || "";
    return segs.find((x) => !co || !x.toLowerCase().replace(/[\u2019']/g, "'").includes(co.replace(/[\u2019']/g, "'"))) || segs[0] || "";
  };
  const phraseInput = (v) => { const i = el("input"); i.value = v; i.className = "phrase"; i.title = "The title to hide or keep. Every job ending in this wording is affected."; return i; };
  const ruleState = (d, title) => {
    const p = titlePhrase(title).toLowerCase();
    if (d.hide.some((x) => p.endsWith(x.toLowerCase()))) return "hide";
    if (d.show.some((x) => p.endsWith(x.toLowerCase()))) return "show";
    return null;
  };

  let jobsCache = null;
  // ---------- needs a look: warning signs that a role can't be sponsored (codes from scripts/signals.py)
  const SIGNALS = [
    { code: "ns", label: "Says it can't sponsor", rec: true,
      why: "The advert itself says the company can't sponsor this role, or wants people who can already work in the UK without sponsorship.",
      fix: "Turn on Always hide. These go against what the site promises.",
      note: "Read from job descriptions, so these appear after each refresh." },
    { code: "tmp", label: "Seasonal, casual or freelance", rec: true,
      why: "Christmas temps, casual and bank shifts, zero-hours and freelance work. Sponsorship needs a proper job with an employer, so these almost never qualify.",
      fix: "Turn on Always hide." },
    { code: "pt", label: "Part-time",
      why: "A part-time role can be sponsored, but the yearly pay must still reach £41,700 even for fewer hours, so very few qualify.",
      fix: "Hide the bar, shop and café ones below. If most look like that, turn on Always hide." },
    { code: "hr", label: "Hourly pay too low for full-time",
      why: "The advert quotes pay per hour that comes to less than £41,700 a year at 37.5 hours a week.",
      fix: "Check the hours. Hide it if it's shift work.",
      note: "Read from job descriptions, so these appear after each refresh." },
  ];
  // Same title checks as scripts/signals.py, so the panel works before the next refresh
  const titleFlags = (j) => {
    const t = j.t || "", ty = j.ty || "", f = new Set(j.f || []);
    if ((/\bpart[- ]?time\b|\bp\/t\b|\b\d{1,2}\s*(?:hrs?|hours)\b/i.test(t) || /part/i.test(ty)) && !/full[- ]?time/i.test(t)) f.add("pt");
    if (/\bfreelance\b|\bseasonal\b|\bchristmas\b|\bfestive\b|\bxmas\b|\btemp\b|\bzero[- ]hours?\b|\bcasual\b|\bbank\s+(?:staff|nurse|worker|shifts?|colleague|support)\b|\bholiday\s+(?:cover|season)\b/i.test(t)
      || /seasonal|casual|freelance/i.test(ty)) f.add("tmp");
    return f;
  };
  async function loadSignals() {
    const box = $("sigCards"); box.replaceChildren(el("p", "Loading…", "muted"));
    const d = await readRules();
    d.auto_hide = d.auto_hide || [];
    jobsCache = (await (await fetch("../data/jobs.json", { cache: "no-store" })).json()).jobs || [];
    const groups = Object.fromEntries(SIGNALS.map((s) => [s.code, { live: [], hidden: 0 }]));
    for (const j of jobsCache) for (const c of titleFlags(j)) if (groups[c]) j.el === "u" || j.el === "x" ? groups[c].hidden++ : groups[c].live.push(j);
    box.replaceChildren();
    let total = 0;
    for (const s of SIGNALS) {
      const g = groups[s.code], on = d.auto_hide.includes(s.code);
      total += g.live.length;
      const card = el("div", null, "sig");
      const head = el("div", null, "bar");
      const h = el("h3", `${s.label} `);
      h.append(on ? tag("Always hidden", "bad") : g.live.length ? tag(`${fmt(g.live.length)} live`, "warn") : tag("None live", "ok"));
      if (s.rec && !on) h.append(" ", tag("Recommended: Always hide", "run"));
      const toggle = btn(on ? "Stop always hiding" : "Always hide", async () => {
        const r = await readRules(); r.auto_hide = (r.auto_hide || []).filter((x) => x !== s.code);
        if (!on) r.auto_hide.push(s.code);
        await writeRules(`${on ? "Stop always hiding" : "Always hide"} roles: ${s.label}`);
        toast(on ? "Saved. These are back on the main list in about 2 minutes." : `Saved. In about 2 minutes ${fmt(g.live.length)} jobs move off the main list. Visitors can still see them by ticking "Include roles unlikely to qualify".`);
        loadSignals();
      }, on ? "small" : "small primary");
      head.append(h, toggle);
      card.append(head, el("p", s.why), el("p", "Suggested: " + s.fix, "small"));
      if (s.note) card.append(el("p", s.note, "muted small"));
      if (on || g.hidden) card.append(el("p", `${fmt(g.hidden)} already hidden.`, "muted small"));
      if (g.live.length) {
        const by = {}; g.live.forEach((j) => (by[j.c] = (by[j.c] || 0) + 1));
        card.append(el("p", "Most from: " + Object.entries(by).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([c, n]) => `${c} (${n})`).join(", "), "muted small"));
        const tbl = el("table"); tbl.className = "tbl"; tbl.hidden = true;
        const body = el("tbody"); tbl.append(body);
        g.live.slice().sort((a, b) => a.c.localeCompare(b.c) || a.t.localeCompare(b.t)).slice(0, 150).forEach((j) => {
          const link = Object.assign(el("a", j.t), { href: j.u, target: "_blank", rel: "noopener" });
          const tr = row([link, j.c, j.ty || "", null]);
          tr.lastChild.append(btn("Hide", async () => {
            await hideOne(j); tr.remove(); loadQuality();
          }, "small"));
          body.append(tr);
        });
        const more = g.live.length > 150 ? ` (first 150 of ${fmt(g.live.length)})` : "";
        const show = btn(`Show jobs${more}`, () => { tbl.hidden = !tbl.hidden; show.textContent = tbl.hidden ? `Show jobs${more}` : "Hide list"; }, "small");
        card.append(show, tbl);
      }
      box.append(card);
    }
    $("sigCount").textContent = total ? `${fmt(total)} live roles to look at` : "Nothing to look at";
  }

  // Visitor reports ("Report this role" on the site), read straight from the form's sheet
  async function renderReports(sheet) {
    const body = $("qReports"); body.replaceChildren();
    if (!sheet) { body.append(row(["", "Set up the form in Site settings to receive reports.", "", "", ""])); return; }
    const d = await readRules();
    const fi = sheet.head.findIndex((h) => /feedback/.test(h));
    const reports = [];
    for (const r of sheet.rows) {
      const text = fi >= 0 ? (r[fi] || "").trim() : "";
      const m = text.match(/^Report role:\s*(.+?)\s*\|\s*(.+?)\s*(?:\|\s*(\S+))?\s*$/i);
      if (m) reports.push({ key: (r.find(isDate) || "").trim() + "|" + text, date: (r.find(isDate) || "").trim(), title: m[1], company: m[2], url: m[3] || "" });
    }
    // One row per role: the same job reported more than once is grouped (by apply link, or title and company)
    const cu = (u) => (u || "").replace(/[?#].*$/, "").replace(/\/$/, "").toLowerCase();
    const groups = new Map();
    for (const x of reports) {
      const g = x.url ? cu(x.url) : (x.title + "|" + x.company).toLowerCase();
      if (!groups.has(g)) groups.set(g, { ...x, keys: [], dates: [] });
      const G = groups.get(g); G.keys.push(x.key); G.dates.push(x.date); G.date = x.date;
    }
    let live = null;
    try { live = new Set((jobsCache || (jobsCache = (await (await fetch("../data/jobs.json", { cache: "no-store" })).json()).jobs || [])).map((j) => cu(j.u))); } catch {}
    const list = [...groups.values()].map((G) => {
      const hs = G.keys.map((k) => d.handled[k]).filter(Boolean);
      return { ...G, h: hs.find((h) => h.action === "hide") || hs[0], gone: live && G.url && !live.has(cu(G.url)) };
    });
    const fresh = list.filter((x) => !x.h).length;
    $("qReportCount").textContent = list.length ? `${fresh} new, ${list.length - fresh} dealt with` : "None yet";
    if (!list.length) { body.append(row(["", "No reports yet. They appear here within a few minutes of being sent.", "", "", ""])); return; }
    // New first; dealt-with reports for jobs that have since closed are folded away
    const newest = (x) => Date.parse(x.date) || 0;
    const show = list.filter((x) => !x.h || !x.gone).sort((a, b) => (!!a.h - !!b.h) || newest(b) - newest(a));
    const old = list.filter((x) => x.h && x.gone);
    const draw = (x) => {
      const title = x.url ? Object.assign(el("a", x.title), { href: x.url, target: "_blank", rel: "noopener" }) : x.title;
      const act = el("span");
      if (!x.h) act.append(btn("Hide", () => handle(x, "hide"), "small"), " ", btn("Ignore", () => handle(x, "ignore"), "small"));
      else act.append(btn("Undo", () => handle(x, "undo"), "small"));
      const status = el("span");
      status.append(!x.h ? tag("New", "warn") : x.h.action === "hide" ? tag("Hidden", "bad") : tag("Ignored", "ok"));
      if (x.keys.length > 1) status.append(" ", tag(`Reported ${x.keys.length} times`, "run"));
      if (x.gone) status.append(" ", tag("No longer on the site", "ok"));
      return row([status, title, x.company, x.date, act]);
    };
    show.forEach((x) => body.append(draw(x)));
    if (old.length) {
      const tr = row(["", null, "", "", ""]);
      const more = btn(`Show ${old.length} older reports for jobs that have closed`, () => { tr.remove(); old.forEach((x) => body.append(draw(x))); }, "small");
      tr.children[1].append(more); body.append(tr);
    }
  }
  async function handle(x, action) {
    const d = await readRules();
    const keys = x.keys || [x.key];
    d.hide_jobs = d.hide_jobs.filter((o) => !keys.includes(o.key));
    for (const key of keys) {
      if (action === "hide") d.handled[key] = { action };
      else if (action === "ignore") d.handled[key] = { action };
      else delete d.handled[key];
    }
    if (action === "hide") d.hide_jobs.push({ u: x.url, t: x.title, c: x.company, key: keys[0] });
    await writeRules(action === "undo" ? "Undo a role report decision" : `${action === "hide" ? "Hide" : "Ignore"} reported role "${x.title}" at ${x.company}`);
    toast(action === "hide" ? "Saved. This job leaves the site in about 2 minutes." : action === "undo" ? "Undone. The job comes back at the next refresh." : "Saved.");
    const sheet = await sheetRows().catch(() => null);
    await renderReports(sheet); loadQuality();
  }

  // Search: paste a job title or link and see what the site does with it
  async function searchJobs() {
    const q = $("qSearch").value.trim();
    const out = $("qSearchRows"); out.replaceChildren();
    if (!q) { $("qSearchMsg").textContent = ""; return; }
    $("qSearchMsg").textContent = "Searching…";
    await loadJobs();
    const d = await readRules();
    const ql = q.toLowerCase();
    const hits = jobsCache.filter((j) => j.u === q || j.t.toLowerCase().includes(ql) || (/^https?:/.test(q) && j.u.startsWith(q)));
    $("qSearchMsg").textContent = hits.length ? `${fmt(hits.length)} live ${hits.length === 1 ? "job matches" : "jobs match"}${hits.length > 50 ? ", showing the first 50" : ""}.` : "No live job matches that. It may have closed, or the title is worded differently.";
    for (const j of hits.slice(0, 50)) {
      const now = j.el === "x" ? tag("Removed by you", "bad") : j.el === "u" ? tag("Hidden (unlikely to qualify)", "bad") : j.el === "s" ? tag("Shown, shortage list", "ok") : tag("Shown", "ok");
      const pending = ruleState(d, j.t);
      const st = el("span"); st.append(now);
      if (pending === "hide" && j.el !== "u" && j.el !== "x") st.append(" ", tag("Hidden from next refresh", "warn"));
      if (pending === "show" && j.el === "u") st.append(" ", tag("Shown from next refresh", "warn"));
      const inp = phraseInput(titlePhrase(j.t, j.c));
      const act = el("span");
      if (j.el !== "x") act.append(btn("Hide this job only", () => hideOne(j).then(loadQuality).then(searchJobs), "small primary"), " ");
      act.append(inp, " ", btn("Hide at all companies", () => hideTitle(inp.value.trim()).then(searchJobs), "small"), " ",
        btn("Keep title", () => decide(inp.value.trim(), "show").then(searchJobs), "small"));
      body2(out, [st, Object.assign(el("a", j.t), { href: j.u, target: "_blank", rel: "noopener" }), j.c, act]);
    }
  }
  const body2 = (tbody, cells) => tbody.append(row(cells));
  $("qSearchBtn").onclick = () => searchJobs().catch((err) => ($("qSearchMsg").textContent = err.message));
  $("qSearch").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); $("qSearchBtn").click(); } });

  async function loadQuality() {
    const d = await readRules();
    const q = (stats && stats.quality) || { review: [] };
    $("qSummary").textContent = `Last refresh hid ${fmt(q.hidden_by_pay)} roles for low advertised pay and ${fmt(q.hidden_by_employer_profile)} front-line roles at store and catering employers. Your rules: ${d.hide.length} hidden, ${d.show.length} kept.`;
    const body = $("qRows"); body.replaceChildren();
    const decided = new Set([...d.hide, ...d.show]);
    (q.review || []).filter((r) => !decided.has(r.phrase)).forEach((r) => {
      const act = el("span");
      act.append(btn("See jobs", () => { $("qSearch").value = r.phrase; $("qSearch").scrollIntoView({ block: "center" }); return searchJobs(); }, "small"), " ",
        btn("Hide at all companies", () => hideTitle(r.phrase), "small"), " ", btn("Keep", () => decide(r.phrase, "show"), "small"));
      body.append(row([r.reported ? tag(`Reported ×${r.reported}`, "bad") : r.auto ? tag("Auto-hidden", "warn") : tag("Shown", "ok"), r.phrase, fmt(r.jobs), `${r.example} (${r.company})`, act]));
    });
    if (!body.children.length) body.append(row(["", "Nothing to review. New titles appear here after each refresh.", "", "", ""]));
    const rules = $("qRules"); rules.replaceChildren();
    [...d.hide.map((p) => [p, "hide"]), ...d.show.map((p) => [p, "show"])].forEach(([p, a]) => {
      rules.append(row([a === "hide" ? tag("Hidden at all companies", "bad") : tag("Kept", "ok"), p, btn("Undo", () => decide(p, "clear"), "small")]));
    });
    d.hide_jobs.filter((o) => (o.key || "").startsWith("manual|")).forEach((o) => {
      rules.append(row([tag("One job hidden", "bad"), `${o.t} (${o.c})`, btn("Undo", () => unhideOne(o), "small")]));
    });
  }

  // ---------- runs
  async function loadRuns() {
    const d = await gh("/actions/workflows/update.yml/runs?per_page=8");
    const body = $("runs"); body.replaceChildren();
    let active = false;
    for (const r of d.workflow_runs) {
      const type = { schedule: "Daily", workflow_dispatch: "Manual", push: "Site update" }[r.event] || r.event;
      let status;
      if (r.status !== "completed") { status = tag(r.status === "queued" ? "Queued" : "Running", "run"); active = true; }
      else status = tag({ success: "Done", failure: "Failed", cancelled: "Cancelled" }[r.conclusion] || r.conclusion, r.conclusion === "success" ? "ok" : r.conclusion === "failure" ? "bad" : "warn");
      const mins = Math.round((new Date(r.status === "completed" ? r.updated_at : Date.now()) - new Date(r.run_started_at || r.created_at)) / 60000);
      const actions = el("span");
      const logs = el("a", "Details"); logs.href = r.html_url; logs.target = "_blank"; logs.rel = "noopener";
      actions.append(logs);
      if (r.status !== "completed") actions.append(" ", btn("Stop", async () => { if (confirm("Stop this run?")) { await gh(`/actions/runs/${r.id}/cancel`, { method: "POST" }); setTimeout(loadRuns, 3000); } }, "danger"));
      body.append(row([when(r.created_at), type, status, mins + " min", actions]));
    }
    $("runNow").disabled = active;
    $("runNow").title = active ? "A refresh is already running" : "";
    clearInterval(pollTimer);
    if (active) pollTimer = setInterval(() => loadRuns().catch(() => {}), 30000);
    else if (pollTimer) loadStats().catch(() => {});
  }
  $("runNow").onclick = async () => {
    $("runNow").disabled = true; $("runMsg").textContent = "Starting…";
    try {
      await gh("/actions/workflows/update.yml/dispatches", { method: "POST", body: JSON.stringify({ ref: "main", inputs: { batch: $("batch").value } }) });
      $("runMsg").textContent = "Started. The site updates by itself when it finishes.";
      setTimeout(loadRuns, 4000);
    } catch (err) { $("runMsg").textContent = err.message; $("runNow").disabled = false; }
  };

  // ---------- seeds file
  async function readSeeds() {
    const f = await gh(`/contents/${SEED_PATH}?ref=main`);
    seedFile = { sha: f.sha, data: JSON.parse(b64decode(f.content)) };
    return seedFile.data;
  }
  async function writeSeeds(data, message) {
    const text = "{\n" + Object.entries(data).map(([k, v]) => "  " + JSON.stringify(k) + ": " + JSON.stringify(v)).join(",\n") + "\n}\n";
    const r = await gh(`/contents/${SEED_PATH}`, { method: "PUT", body: JSON.stringify({ message, content: b64encode(text), sha: seedFile.sha, branch: "main" }) });
    seedFile.sha = r.content.sha;
  }
  async function addSeed(company, link) {
    const data = await readSeeds();
    const name = Object.keys(data).find((k) => k.toLowerCase() === company.toLowerCase()) || company;
    const boards = data[name] || [];
    if (!boards.some((b) => b.url === link)) boards.push({ url: link });
    data[name] = boards;
    await writeSeeds(data, `Add ${name} job board`);
  }
  async function loadSeeds() {
    const data = await readSeeds();
    const body = $("seeds"); body.replaceChildren();
    const names = Object.keys(data).filter((k) => !k.startsWith("_"));
    $("seedCount").textContent = names.length + " companies";
    for (const name of names) {
      for (const b of data[name]) {
        let board;
        if (b.url) { board = el("a", platformOf(b.url)); board.href = b.url; board.target = "_blank"; board.rel = "noopener"; }
        else board = el("span", `${ATS_NAMES[b.ats] || b.ats}: ${b.token}`);
        const remove = btn("Remove", async () => {
          if (!confirm(`Remove this board for ${name}? Jobs already found stay until the board is rechecked.`)) return;
          const d = await readSeeds();
          d[name] = (d[name] || []).filter((x) => JSON.stringify(x) !== JSON.stringify(b));
          if (!d[name].length) delete d[name];
          await writeSeeds(d, `Remove ${name} job board`);
          loadSeeds();
        }, "danger");
        body.append(row([name, board, refreshStatus(name), remove]));
      }
    }
  }
  $("addSeed").onsubmit = async (e) => {
    e.preventDefault();
    const f = e.target, company = f.company.value.trim(), link = f.link.value.trim();
    $("seedMsg").textContent = "Saving…";
    try { await addSeed(company, link); f.reset(); $("seedMsg").textContent = `Added ${company}. Run a quick refresh to see its jobs now, or wait for tomorrow's.`; loadSeeds(); }
    catch (err) { $("seedMsg").textContent = err.message; }
  };

  async function addRejected(link) {
    const data = await readSeeds();
    const list = data._rejected || [];
    if (!list.includes(link)) list.push(link);
    data._rejected = list;
    await writeSeeds(data, "Reject a suggested job board");
  }

  // Suggestions: from the Google Form sheet and from GitHub issues. Everything stays listed with its status.
  function parseCsv(text) {
    const rows = []; let row = [], cell = "", q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) { if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') q = false; else cell += c; }
      else if (c === '"') q = true; else if (c === ",") { row.push(cell); cell = ""; }
      else if (c === "\n") { row.push(cell); rows.push(row); row = []; cell = ""; } else if (c !== "\r") cell += c;
    }
    if (cell || row.length) { row.push(cell); rows.push(row); }
    return rows;
  }
  // Private link to the form responses. Kept in this browser only, never in site/config.js, which is public.
  const SHEET_KEY = "sponsorlive-sheet-link";
  $("sheetSave").onclick = async () => {
    const url = $("sheetLink").value.trim();
    if (!/^https:\/\/script\.google\.com\/macros\/s\/.+\/exec\?key=.+/.test(url)) { $("sheetMsg").textContent = "That should start with https://script.google.com/macros/s/ and end with ?key= and your key."; return; }
    localStorage.setItem(SHEET_KEY, url); $("sheetLink").value = ""; $("sheetMsg").textContent = "Saved on this device. Loading…";
    await loadSuggestions();
    $("sheetMsg").textContent = $("sheetSetup").open ? "Saved, but the responses couldn't be read. Check the link and key." : "Saved on this device.";
  };
  const isLink = (c) => /^https?:\/\//i.test((c || "").trim());
  const isDate = (c) => /^\d{1,2}\/\d{1,2}\/\d{2,4}/.test((c || "").trim());

  async function sheetRows() {
    const url = localStorage.getItem(SHEET_KEY);
    $("sheetSetup").open = !url;
    if (!url) return null;
    let text = "";
    try { text = await (await fetch(url, { cache: "no-store" })).text(); } catch {}
    if (!text.includes(",") || /^\s*</.test(text)) { $("sheetSetup").open = true; throw new Error("Couldn't read the form responses. Check the private link under Feedback from visitors."); }
    const rows = parseCsv(text);
    const head = (rows.shift() || []).map((h) => h.trim().toLowerCase());
    return { rows, head };
  }

  function renderFeedback(sheet) {
    const body = $("fbs"); body.replaceChildren();
    if (!sheet) { $("fbCount").textContent = "Private link not set up on this device"; return; }
    const fi = sheet.head.findIndex((h) => /feedback/.test(h));
    const ri = sheet.head.findIndex((h) => /rating/.test(h));
    const hidden = new Set(JSON.parse(localStorage.getItem("sponsorlive-hidden-feedback") || "[]"));
    const items = [];
    for (const r of sheet.rows) {
      const text = fi >= 0 ? (r[fi] || "").trim() : "";
      if (/^Report role:/i.test(text)) continue;  // shown under Quality check instead
      const rating = ri >= 0 ? parseInt(r[ri], 10) || 0 : 0;
      const date = (r.find(isDate) || "").trim();
      if ((text || rating) && !hidden.has(date + text + rating)) items.push({ date, text, rating });
    }
    const rated = items.filter((x) => x.rating);
    const avg = rated.length ? (rated.reduce((s, x) => s + x.rating, 0) / rated.length).toFixed(1) : null;
    $("fbCount").textContent = items.length ? items.length + " notes" + (avg ? ` · average rating ${avg} / 5 from ${rated.length}` : "") : "None yet";
    if (!items.length) { body.append(row(["", "Nothing yet.", ""])); return; }
    for (const it of items.reverse()) {
      body.append(row([it.date, (it.rating ? "★".repeat(it.rating) + "☆".repeat(5 - it.rating) + "  " : "") + (it.text || ""), btn("Hide", (ev) => {
        hidden.add(it.date + it.text + it.rating);
        localStorage.setItem("sponsorlive-hidden-feedback", JSON.stringify([...hidden]));
        ev.target.closest("tr").remove();
      })]));
    }
  }

  function parseIssue(i) {
    const body = i.body || "";
    const m = body.match(/###\s*Company name\s*\n+([^\n]+)/i);
    const company = (m ? m[1] : i.title.replace(/^\s*suggest(ion)?:?\s*/i, "")).trim();
    const link = (body.match(/https?:\/\/[^\s)>\]]+/) || [""])[0];
    return { company, link };
  }

  async function removeSeedLink(company, link) {
    const d = await readSeeds();
    for (const k of Object.keys(d)) {
      if (k.startsWith("_") || !Array.isArray(d[k])) continue;
      d[k] = d[k].filter((b) => (b.url || "").toLowerCase() !== link.toLowerCase());
      if (!d[k].length) delete d[k];
    }
    await writeSeeds(d, `Undo approval for ${company}`);
  }
  async function removeRejected(link) {
    const d = await readSeeds();
    d._rejected = (d._rejected || []).filter((x) => x.toLowerCase() !== link.toLowerCase());
    await writeSeeds(d, "Undo a rejected suggestion");
  }

  async function loadSuggestions() {
    const body = $("sugs"); body.replaceChildren();
    const data = await readSeeds();
    const approved = new Set(Object.entries(data).filter(([k]) => !k.startsWith("_")).flatMap(([, v]) => v).map((b) => (b.url || "").toLowerCase()).filter(Boolean));
    const rejected = new Set((data._rejected || []).map((x) => x.toLowerCase()));
    const items = [];

    let sheet = null;
    try { sheet = await sheetRows(); } catch (err) { body.append(row([err.message, "", "", "", ""])); }
    renderFeedback(sheet);
    renderReports(sheet).catch((err) => { $("qReports").replaceChildren(row([err.message, "", "", "", ""])); });
    if (sheet) {
      const ci = sheet.head.findIndex((h) => /company/.test(h)), li = sheet.head.findIndex((h) => /link|url|careers/.test(h));
      for (const r of sheet.rows) {
        const link = ((li >= 0 ? r[li] : r.find(isLink)) || "").trim();
        const company = ((ci >= 0 ? r[ci] : "") || "").trim();
        if (company && link) items.push({ company, link, source: "form", date: (r.find(isDate) || "").trim() });
      }
    }
    const issues = await gh("/issues?labels=board-suggestion&state=all&per_page=100");
    for (const i of issues) {
      const { company, link } = parseIssue(i);
      if (link) items.push({ company, link, source: "GitHub", issue: i });
    }

    const seen = new Set();
    let waiting = 0;
    for (const it of items.reverse()) {
      const key = it.link.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      const status = approved.has(key) ? "approved" : rejected.has(key) ? "rejected" : "new";
      if (status === "new") waiting++;
      const a = el("a", (() => { try { return new URL(it.link).hostname; } catch { return it.link; } })());
      if (isLink(it.link)) { a.href = it.link; a.target = "_blank"; a.rel = "noopener"; }
      const statusCell = el("span");
      statusCell.append(status === "approved" ? tag("Approved", "ok") : status === "rejected" ? tag("Rejected", "bad") : tag("New", "run"), " ", refreshStatus(it.company));
      const actions = el("span");
      const act = (label, fn, cls) => btn(label, async (ev) => {
        ev.target.disabled = true;
        try { await fn(); await loadSuggestions(); loadSeeds(); } catch (err) { alert(err.message); ev.target.disabled = false; }
      }, cls);
      if (status === "new") {
        actions.append(
          act("Approve", async () => {
            await addSeed(it.company, it.link);
            if (it.issue) await gh(`/issues/${it.issue.number}/comments`, { method: "POST", body: JSON.stringify({ body: "Thanks! Added. Its jobs will appear after the next refresh if it's a licensed sponsor and its careers site can be read." }) });
          }, "primary"), " ",
          act("Reject", async () => {
            await addRejected(it.link);
            if (it.issue && it.issue.state === "open") await gh(`/issues/${it.issue.number}`, { method: "PATCH", body: JSON.stringify({ state: "closed", state_reason: "not_planned" }) });
          }, "danger"));
      } else if (status === "approved") {
        actions.append(act("Undo", () => removeSeedLink(it.company, it.link)));
      } else {
        actions.append(act("Undo", async () => {
          await removeRejected(it.link);
          if (it.issue && it.issue.state === "closed") await gh(`/issues/${it.issue.number}`, { method: "PATCH", body: JSON.stringify({ state: "open" }) });
        }));
      }
      body.append(row([`${it.company} (${it.source})`, a, platformOf(it.link), statusCell, actions]));
    }
    $("sugCount").textContent = waiting ? waiting + " waiting" : "None waiting";
    if (!seen.size) body.append(row(["Nothing yet.", "", "", "", ""]));
  }

  // ---------- site settings (site/config.js)
  const CONFIG_PATH = "site/config.js";
  let configSha = null, configData = null;
  async function loadSettings() {
    const f = await gh(`/contents/${CONFIG_PATH}?ref=main`);
    configSha = f.sha;
    const text = b64decode(f.content);
    configData = JSON.parse(text.slice(text.indexOf("{"), text.lastIndexOf("}") + 1));
    const form = $("settings");
    for (const el2 of form.elements) if (el2.name && el2.name in configData) el2.value = configData[el2.name] || (el2.type === "color" ? "#16a34a" : "");
  }
  $("settings").onsubmit = async (e) => {
    e.preventDefault();
    const form = e.target, msg = $("setMsg");
    const next = { ...configData };
    for (const el2 of form.elements) if (el2.name) next[el2.name] = el2.value.trim();
    delete next.suggestionsCsvUrl;  // this file is public, so the responses link must never be saved here
    for (const k of ["alertFormAction", "featureContactUrl", "suggestEndpoint", "suggestGoogleFormPrefill", "reviewFormPrefill"])
      if (next[k] && !/^(https:\/\/|mailto:)/i.test(next[k])) { msg.textContent = "Links must start with https:// (or mailto: for the contact link)."; return; }
    msg.textContent = "Publishing…";
    try {
      // fetch the latest copy first, so a change made elsewhere never blocks the save
      const latest = await gh(`/contents/${CONFIG_PATH}?ref=main`);
      configSha = latest.sha;
      const text = "// Site settings. Easiest to change from the control centre (/admin), which keeps this file valid.\nwindow.SPONSORLIVE_CONFIG = " + JSON.stringify(next, null, 2) + ";\n";
      const r = await gh(`/contents/${CONFIG_PATH}`, { method: "PUT", body: JSON.stringify({ message: "Update site settings", content: b64encode(text), sha: configSha, branch: "main" }) });
      configSha = r.content.sha; configData = next;
      msg.textContent = "Saved. Live in about a minute (refresh the site to see it).";
      setTimeout(loadRuns, 5000);
    } catch (err) { msg.textContent = err.message; }
  };

  // ---------- popular jobs (GoatCounter API)
  const GC_KEY = "sponsorlive-gc-token";
  const GC_API = "https://advithashoksponsorlive.goatcounter.com/api/v0";
  let gcToken = localStorage.getItem(GC_KEY) || "";

  async function gcFetch(path) {
    const r = await fetch(GC_API + path, { headers: { Authorization: "Bearer " + gcToken } });
    if (!r.ok) throw new Error(r.status === 403 ? "Token rejected. Check it has Read permission." : "GoatCounter error: " + r.status);
    return r.json();
  }

  $("gcSave").onclick = () => {
    gcToken = $("gcToken").value.trim();
    if (!gcToken) { $("gcMsg").textContent = "Paste a token first."; return; }
    localStorage.setItem(GC_KEY, gcToken);
    $("gcToken").value = "";
    $("gcMsg").textContent = "Saved.";
    loadPopular();
  };

  async function loadPopular() {
    if (!gcToken) { $("gcSetup").hidden = false; return; }
    $("gcSetup").hidden = true;
    $("popularPeriod").hidden = false;
    const period = $("gcPeriod").value;
    const now = new Date();
    let start;
    if (period === "day") start = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    else if (period === "week") { start = new Date(now); start.setDate(start.getDate() - 7); }
    else { start = new Date(now); start.setDate(start.getDate() - 30); }
    const sf = start.toISOString().slice(0, 19) + "Z";
    const ef = now.toISOString().slice(0, 19) + "Z";
    try {
      // GoatCounter /stats/hits has no filter param; fetch pages and paginate with exclude_paths
      let allHits = [], excludeIds = [], hasMore = true;
      while (hasMore && excludeIds.length < 500) {
        const exc = excludeIds.length ? "&exclude_paths=" + excludeIds.join(",") : "";
        const data = await gcFetch(`/stats/hits?start=${sf}&end=${ef}&limit=100${exc}`);
        const hits = data.hits || [];
        for (const h of hits) {
          if (h.path && h.path.startsWith("apply/") && h.path !== "apply/") allHits.push(h);
          excludeIds.push(h.path_id);
        }
        hasMore = data.more && hits.length > 0;
      }

      // parse apply/Company/Title paths
      const jobs = allHits.map(h => {
        const parts = h.path.replace(/^apply\//, "").split("/");
        const company = decodeURIComponent(parts[0] || "");
        const title = decodeURIComponent(parts.slice(1).join("/") || "");
        return { company, title, count: h.count || 0 };
      }).sort((a, b) => b.count - a.count);

      // summary stats
      const totalClicks = jobs.reduce((s, j) => s + j.count, 0);
      const uniqueJobs = jobs.length;
      const topCompanies = {};
      jobs.forEach(j => { topCompanies[j.company] = (topCompanies[j.company] || 0) + j.count; });
      const topCo = Object.entries(topCompanies).sort((a, b) => b[1] - a[1]).slice(0, 3);

      const box = $("popularStats"); box.replaceChildren(); box.hidden = false;
      [["Apply clicks", fmt(totalClicks)], ["Unique jobs clicked", fmt(uniqueJobs)],
       ["Top company", topCo[0] ? `${topCo[0][0]} (${topCo[0][1]})` : "-"]]
        .forEach(([label, v]) => { const d = el("div", null, "stat"); d.append(el("b", v), el("span", label)); box.append(d); });

      // table
      const body = $("popularRows"); body.replaceChildren();
      $("popularTable").hidden = false;
      if (!jobs.length) { body.append(row(["", "No apply clicks tracked yet", "", ""])); return; }
      jobs.slice(0, 50).forEach((j, i) => {
        body.append(row([i + 1, j.title, j.company, fmt(j.count)]));
      });
    } catch (err) {
      $("gcMsg").textContent = err.message;
      $("gcSetup").hidden = false;
      $("popularPeriod").hidden = true;
    }
  }

  $("loadPopular").onclick = loadPopular;
  $("gcPeriod").onchange = loadPopular;

  // ---------- start
  async function start() {
    $("login").hidden = true; $("app").hidden = false; $("signout").hidden = false;
    try {
      const me = await gh("https://api.github.com/user").catch(() => null);
      $("who").textContent = me ? `Signed in as ${me.login}` : "Signed in";
      await loadStats();
      await Promise.all([loadRuns(), loadSeeds(), loadSettings(), loadQuality(), loadPopular(), loadSignals().catch((e) => ($("sigCards").textContent = "Couldn't load: " + e.message))]);
      await loadSuggestions();
    } catch (err) { if (token) $("who").textContent = "Something went wrong: " + err.message; }
  }
  $("reloadAll").onclick = start;
  token ? start() : signOut();
})();
