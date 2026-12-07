// Sponsor Scout by Advith Ashok (github.com/Advith023/sponsor-live-jobs). Copyright (c) 2026 Advith Ashok. All rights reserved. Not licensed for reuse; see LICENSE.
// Application tracker: everything is stored in this browser (localStorage). Nothing is sent anywhere.
const $ = id => document.getElementById(id);
const stages = ['Saved', 'Applied', 'Interview', 'Offer', 'Rejected', 'Withdrawn'];
const sponsors = ['Unknown', 'Asked recruiter', 'Confirmed', 'Not offered'];
const groups = {
 'The role': [
  ['title', 'Role title'], ['employer', 'Company'], ['location', 'Location'], ['salary', 'Salary'],
  ['url', 'Job link', 'url'], ['deadline', 'Deadline', 'date']],
 'Your application': [
  ['stage', 'Stage', stages], ['applied', 'Date applied', 'date'], ['next', 'Next step'],
  ['nextDate', 'Next step date', 'date'], ['contact', 'Recruiter or contact']],
 'Sponsorship': [
  ['sponsor', 'Sponsorship for this role', sponsors], ['sponsorNotes', 'Sponsorship notes', 'textarea']],
 'Notes': [['notes', 'Notes', 'textarea']]
};
// Optional research, folded away in the form
const research = [
 ['register', 'Sponsor register check', 'textarea'],
 ['requirements', 'Key requirements', 'textarea'],
 ['questions', 'Questions for the recruiter', 'textarea']
];
const schema = [...Object.values(groups).flat(), ...research];
const defaults = Object.fromEntries(schema.map(([key,, type]) => [key, Array.isArray(type) ? type[0] : '']));
const key = 'career-pipeline-v1';

// Records from the older, longer tracker: map them across, keep every old field in storage
function migrate(row) {
 if (!row || typeof row !== 'object' || row.v === 2) return row;
 const join = (...parts) => parts.map(p => (p || '').trim()).filter(Boolean).join('\n');
 const stage = {Researching: 'Saved', 'Ready for approval': 'Saved', Submitted: 'Applied', 'Receipt verified': 'Applied', Skipped: 'Withdrawn'}[row.stage] || row.stage;
 const sponsor = {Tentative: 'Unknown', 'Confirmed for this role': 'Confirmed', Unavailable: 'Not offered'}[row.sponsor] || row.sponsor;
 return {
  ...row, v: 2,
  stage: stages.includes(stage) ? stage : 'Saved',
  sponsor: sponsors.includes(sponsor) ? sponsor : 'Unknown',
  sponsorNotes: row.sponsorNotes ?? join(row.source, row.rtw),
  nextDate: row.nextDate ?? row.follow ?? '',
  notes: row.notes ?? join(row.mailNote, row.blockerNote),
  register: row.register ?? row.check7 ?? '',
  requirements: row.requirements || row.check4 || '',
  questions: row.questions || row.check6 || ''
 };
}
const load = () => JSON.parse(localStorage.getItem(key) || '[]').map(migrate).map(row => ({...defaults, ...row}));
let rows = load();
let editing, draftExtra;
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const options = values => values.map(v => '<option>' + esc(v) + '</option>').join('');
const norm = value => (value || '').normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
const today = () => new Intl.DateTimeFormat('en-CA', {timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit'}).format(new Date());
const date = value => value ? new Intl.DateTimeFormat('en-GB', {dateStyle: 'medium', timeZone: 'UTC'}).format(new Date(value + 'T00:00:00Z')) : '';
const cleanUrl = u => (u || '').replace(/[?#].*$/, '').replace(/\/$/, '');
function duplicates(row) {
 return rows.filter(o => o.id !== row.id && (
  (row.url && o.url && cleanUrl(row.url) === cleanUrl(o.url)) ||
  (norm(row.employer) && norm(row.employer) === norm(o.employer) && norm(row.title) === norm(o.title))));
}
function persist(next) {
 localStorage.setItem(key, JSON.stringify(next));
 rows = next;
 render();
}

// ---------- list
const filterSpec = [['search', 'Search'], ['stage', 'Stage', stages], ['sponsor', 'Sponsorship', sponsors], ['deadline', 'Deadline', ['Next 7 days', 'Passed', 'No deadline']]];
$('filters').innerHTML = filterSpec.map(([id, label, values]) => '<label>' + label + (values
 ? '<select id="f-' + id + '"><option value="">All</option>' + options(values) + '</select>'
 : '<input id="f-search" type="search" placeholder="Company, role or contact">') + '</label>').join('');
$('filters').addEventListener('input', render);
function visible(row) {
 const f = id => $('f-' + id).value;
 const week = new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);
 const dl = !row.deadline ? 'No deadline' : row.deadline < today() ? 'Passed' : row.deadline <= week ? 'Next 7 days' : 'Later';
 return [row.employer, row.title, row.contact, row.location].join(' ').toLowerCase().includes(f('search').toLowerCase()) &&
  ['stage', 'sponsor'].every(id => !f(id) || f(id) === row[id]) && (!f('deadline') || f('deadline') === dl);
}
const order = r => r.nextDate || r.deadline || '9999';
function render() {
 const shown = rows.filter(visible).sort((a, b) => order(a).localeCompare(order(b)));
 const n = s => rows.filter(r => s.includes(r.stage)).length;
 const stats = [['Saved', n(['Saved'])], ['Applied', n(['Applied', 'Interview', 'Offer', 'Rejected'])], ['Interviews', n(['Interview', 'Offer'])], ['Offers', n(['Offer'])]];
 $('stats').innerHTML = stats.map(([label, v]) => '<div class="stat"><strong>' + v + '</strong><span>' + label + '</span></div>').join('');
 $('count').textContent = shown.length + ' of ' + rows.length + ' roles';
 if (!shown.length) {
  $('results').innerHTML = '<div class="empty"><h2>' + (rows.length ? 'No matching roles' : 'No applications yet') + '</h2><p>' +
   (rows.length ? 'Clear the filters to see all your roles.' : 'Paste a job advert and we\'ll fill in the details, or press "+ Track" on any job on Sponsor Scout.') +
   '</p><button id="empty-action">' + (rows.length ? 'Clear filters' : 'Add your first role') + '</button></div>';
  $('empty-action').onclick = () => rows.length ? (filterSpec.forEach(([id]) => $('f-' + id).value = ''), render()) : $('paste-role').click();
  return;
 }
 $('results').innerHTML = '<div class="table"><table><thead><tr>' + ['Role', 'Sponsorship', 'Stage', 'Deadline', 'Next step'].map(v => '<th scope="col">' + v + '</th>').join('') + '</tr></thead><tbody>' +
  shown.map(r => {
   const passed = r.deadline && r.deadline < today() && r.stage === 'Saved';
   return '<tr><td><button class="role" data-edit="' + esc(r.id) + '">' + esc(r.title) + '</button>' +
    '<span class="muted">' + esc(r.employer) + (r.location ? ' · ' + esc(r.location) : '') + (r.fit ? ' · CV match ' + esc(r.fit) + '%' : '') + '</span>' +
    (r.url ? '<a class="muted" href="' + esc(r.url) + '" target="_blank" rel="noopener">Job advert ↗</a> ' : '') +
    '<button data-attachments="' + esc(r.id) + '">CV & cover letter</button></td>' +
    '<td><span class="pill ' + (r.sponsor === 'Confirmed' ? 'yes' : r.sponsor === 'Not offered' ? 'no' : '') + '">' + esc(r.sponsor) + '</span></td>' +
    '<td>' + esc(r.stage) + (r.applied ? '<span class="muted">Applied ' + date(r.applied) + '</span>' : '') + '</td>' +
    '<td>' + (date(r.deadline) || '<span class="muted">None</span>') + (passed ? '<span class="muted">Passed</span>' : '') + '</td>' +
    '<td>' + esc(r.next || '') + (r.nextDate ? '<span class="muted">' + date(r.nextDate) + '</span>' : '') + '</td></tr>';
  }).join('') + '</tbody></table></div>';
}

// ---------- add / edit
const field = ([name, label, type = 'text']) => '<label>' + label + (Array.isArray(type)
 ? '<select name="' + name + '">' + options(type) + '</select>'
 : type === 'textarea' ? '<textarea name="' + name + '"></textarea>'
 : '<input name="' + name + '" type="' + type + '"' + (['employer', 'title'].includes(name) ? ' required' : '') + '>') + '</label>';
function openEditor(id, draft) {
 editing = rows.find(r => r.id === id);
 draftExtra = draft;
 const row = editing || {...defaults, ...draft};
 $('heading').textContent = editing ? 'Edit role' : 'Add role';
 $('remove').hidden = !editing;
 $('notice').textContent = '';
 $('applied-q').hidden = !!editing;
 document.querySelector('[name=appliedq][value=Saved]').checked = true;
 $('fields').innerHTML = Object.entries(groups).map(([g, fs]) => '<fieldset><legend>' + g + '</legend>' + fs.map(field).join('') + '</fieldset>').join('') +
  '<details class="research"' + (research.some(([k]) => row[k]) ? ' open' : '') + '><summary>Research (optional)</summary>' +
  '<p class="fine">Check the company on the <a href="https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers" target="_blank" rel="noopener">register of licensed sponsors</a> under its legal name. A licence means the company can sponsor; whether it will for this role is up to them, so ask.</p>' +
  research.map(field).join('') + '</details>';
 for (const [name] of schema) $('form').elements[name].value = row[name] ?? '';
 $('form').elements.appliedq.forEach(r => r.onchange = () => { $('form').elements.stage.value = r.value; if (r.value === 'Applied' && !$('form').elements.applied.value) $('form').elements.applied.value = today(); });
 $('editor').showModal();
}
$('form').onsubmit = e => {
 e.preventDefault();
 const values = Object.fromEntries([...new FormData(e.target)].filter(([n]) => n !== 'appliedq').map(([n, v]) => [n, v.trim()]));
 const row = {...(editing || draftExtra || {}), ...values, v: 2, id: editing?.id || crypto.randomUUID()};
 if (row.stage !== 'Saved' && !row.applied && (!editing || editing.stage === 'Saved')) row.applied = today();
 try { persist([...rows.filter(r => r.id !== row.id), row]); $('editor').close(); }
 catch { $('notice').textContent = 'Could not save in this browser. Export a backup before making more changes.'; }
};
$('remove').onclick = () => { if (editing && confirm('Delete this role?')) { persist(rows.filter(r => r.id !== editing.id)); $('editor').close(); } };

// ---------- read a pasted job advert, on this device, no AI needed
const PLACES = ['London','Manchester','Birmingham','Leeds','Glasgow','Edinburgh','Bristol','Liverpool','Newcastle','Sheffield','Nottingham','Leicester','Cardiff','Belfast','Cambridge','Oxford','Reading','Brighton','Southampton','Portsmouth','Milton Keynes','Coventry','Bath','Exeter','Plymouth','York','Aberdeen','Dundee','Swansea','Norwich','Ipswich','Derby','Stoke','Bournemouth','Guildford','Slough','Watford','Luton','Northampton','Peterborough','Cheltenham','Gloucester','Warrington','Chester','Bradford','Hull','Sunderland','Middlesbrough','Durham','Lincoln','Canterbury','Basingstoke','Crawley','Swindon','Stevenage','Farnborough','Wolverhampton','Huddersfield','Preston','Bolton','Inverness','Stirling','Remote','Hybrid'];
let jobsIndex;  // Sponsor Scout's own live jobs, loaded once, used to fill from a link or spot the company
async function loadJobs() {
 if (jobsIndex !== undefined) return jobsIndex;
 try { jobsIndex = (await (await fetch('../data/jobs.json')).json()).jobs || []; } catch { jobsIndex = []; }
 return jobsIndex;
}
const ukDate = raw => {
 if (!raw) return '';
 const t = raw.replace(/(\d)(st|nd|rd|th)\b/i, '$1').replace(/,/g, ' ').trim();
 const m = t.match(/^(\d{1,2})[\/.-](\d{1,2})[\/.-](\d{2,4})$/);  // UK order: day/month/year
 const hasYear = /\d{4}/.test(t);
 let d = m ? new Date(Date.UTC(+(m[3].length === 2 ? '20' + m[3] : m[3]), +m[2] - 1, +m[1])) : new Date((hasYear ? t : t + ' ' + new Date().getFullYear()) + ' UTC');
 if (isNaN(d)) return '';
 if (!hasYear && !m && d < new Date(Date.now() - 86400000 * 31)) d.setUTCFullYear(d.getUTCFullYear() + 1);
 return d.toISOString().slice(0, 10);
};
function readAdvert(text, jobs) {
 const rawLines = text.split(/\r?\n/).filter(l => l.trim());
 const bullet = rawLines.map(l => /^\s*([•*·\-–—]|\d+[.)])\s/.test(l));
 const lines = rawLines.map(l => l.replace(/^\s*([•*·\-–—]|\d+[.)])\s+/, '').trim());
 const JOBWORD = /\b(analyst|engineer|developer|scientist|manager|executive|officer|assistant|associate|lead|head|director|consultant|designer|specialist|coordinator|administrator|advisor|adviser|architect|accountant|solicitor|lawyer|counsel|paralegal|nurse|doctor|teacher|lecturer|researcher|technician|chef|planner|recruiter|partner|intern|graduate|apprentice|representative|agent|writer|editor|producer|programmer|tester|owner|operator|supervisor|controller|buyer|surveyor)\b/i;
 const NAV = /cookie|sign in|log ?in|menu|skip to|^apply|share|save job|search|careers?$|^jobs?$|promoted|applicants|^home$/i;
 const out = {};
 const label = re => { for (const l of lines) { const m = l.match(new RegExp('^(?:' + re + ')\\s*[:\\-]\\s*(.{2,120})$', 'i')); if (m) return m[1].trim(); } return ''; };
 out.title = label('job title|role|position|vacancy') ||
  lines.slice(0, 15).find(l => l.length < 90 && JOBWORD.test(l) && !NAV.test(l) && !/\s{2,}/.test(l) && !/[.!?]$/.test(l)) ||
  lines.find(l => l.length > 3 && l.length < 90 && !NAV.test(l) && !/\s{2,}/.test(l)) || '';
 // LinkedIn and many boards put "Company · Location" on the line under the title
 const ti = lines.indexOf(out.title), under = ti >= 0 ? lines[ti + 1] || '' : '';
 if (/\s[·•|]\s/.test(under)) out._co2 = under.split(/\s[·•|]\s/)[0].trim();
 out.title = out.title.replace(/\s+(at|@|-|\|)\s+.*$/, m => (out._co = m.replace(/^\s+(at|@|-|\|)\s+/, ''), ''));
 // company: a label, a known sponsor named in the advert, "About X", or "Title at X"
 out.employer = label('company|employer|organisation|organization|hiring company') || (out._co2 && !PLACES.some(p => out._co2.includes(p)) ? out._co2 : '');
 delete out._co2;
 if (!out.employer && jobs.length) {
  const lower = ' ' + text.toLowerCase().replace(/[^a-z0-9&]+/g, ' ') + ' ';
  let best = '';
  for (const c of new Set(jobs.map(j => j.c))) { const k = ' ' + c.toLowerCase().replace(/[^a-z0-9&]+/g, ' ').trim() + ' '; if (k.length > 4 && k.length > best.length + 2 && lower.includes(k)) best = c; }
  out.employer = best;
 }
 if (!out.employer) { const a = lines.map(l => l.match(/^about\s+(?!the role|the job|you|us|this)(.{2,50})$/i)).find(Boolean); out.employer = a ? a[1].replace(/[:.]$/, '') : out._co || ''; }
 delete out._co;
 out.location = label('location|based in|office|workplace');
 if (!out.location) { for (const p of PLACES) if (new RegExp('\\b' + p + '\\b', 'i').test(text)) { out.location = p; break; } }
 const sal = text.match(/£\s?\d[\d,.]*\s?k?(?:\s*(?:-|to|–)\s*£?\s?\d[\d,.]*\s?k?)?(?:\s*(?:per|a|an|\/|p\.?)\s*(?:annum|year|yr|hour|hr|day|a\.?|h))?/i);
 out.salary = sal ? sal[0].trim() : (label('salary|pay|compensation') || '');
 const dl = text.match(/(?:closing date|deadline|apply by|applications? close[sd]?(?: on)?|closes(?: on)?)\s*[:\-]?\s*(?:on\s+)?([0-9]{1,2}(?:st|nd|rd|th)?[\s\/.-]+[A-Za-z0-9]{1,9}(?:[\s\/.-]+\d{2,4})?|[A-Za-z]+\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?)/i);
 out.deadline = dl ? ukDate(dl[1]) : '';
 const sentences = lines.flatMap(l => l.split(/(?<=[.!?])\s+/));
 out.sponsorNotes = sentences.filter(x => /sponsor|visa|right to work|work permit|skilled worker/i.test(x) && x.length < 300).slice(0, 3).join(' ');
 if (/(unable|not able|cannot|can't|do not|don't|will not|won't|not)\s+(?:currently\s+)?(?:to\s+)?(?:offer|provide|support|sponsor)\w*\s+(?:\w+\s+){0,3}sponsor|no\s+(?:visa\s+)?sponsorship|without\s+(?:the\s+need\s+for\s+)?(?:visa\s+)?sponsorship/i.test(out.sponsorNotes || '')) out.sponsor = 'Not offered';
 const head = lines.findIndex(l => /^(requirements|essential|what you('|’)ll need|what we('|’)re looking for|you('|’)ll have|about you|skills|experience|qualifications|who you are|you have)\b.{0,40}$/i.test(l));
 if (head >= 0) {
  const stop = l => /:\s|sponsor|visa|right to work|salary|closing|apply|^about\b|benefits|what we offer/i.test(l);
  const take = [];
  for (let i = head + 1; i < lines.length && take.length < 6; i++) {
   if (stop(lines[i]) || lines[i].length > 180 || (bullet[head + 1] && !bullet[i])) break;
   take.push(lines[i]);
  }
  if (take.length) out.requirements = take.join('; ');
 }
 return Object.fromEntries(Object.entries(out).filter(([, v]) => v));
}
const looksLikeAiReply = t => (t.match(/^\s*[*-]*\s*\**\s*(role title|company|location|salary|job link|deadline|sponsorship notes|key requirements)\s*\**\s*:/gim) || []).length >= 3;

// ---------- fill with AI: the person copies a prompt into any AI chat, then pastes the reply back
const aiFields = [
 ['title', 'Role title'], ['employer', 'Company'], ['location', 'Location'], ['salary', 'Salary'], ['url', 'Job link'],
 ['deadline', 'Deadline'], ['sponsorNotes', 'Sponsorship notes'], ['requirements', 'Key requirements'], ['questions', 'Questions for the recruiter']
];
const prompt = 'Read the job advert below and reply with only these lines, filled in. Leave a line empty if the advert does not say. Write dates as YYYY-MM-DD. No other text.\n\n' +
 'Role title:\nCompany:\nLocation:\nSalary:\nJob link:\nDeadline:\n' +
 'Sponsorship notes: (anything the advert says about visa sponsorship or right to work)\n' +
 'Key requirements: (the 3 to 5 most important, on one line)\n' +
 'Questions for the recruiter: (anything unclear, especially about sponsorship)\n\n' +
 'Job advert:\n[paste the full advert text here]';
$('ai-prompt').value = prompt;
const labelKey = new Map([...aiFields, ...schema].flatMap(([k, l]) => [[l.toLowerCase(), k], [k.toLowerCase(), k]]).concat([['employer', 'employer'], ['job title', 'title'], ['role', 'title'], ['url', 'url'], ['link', 'url'], ['closing date', 'deadline']]));
function parseReply(input) {
 const text = input.trim().replace(/^```[a-z]*\s*\n?|\n?```$/gi, '').trim();
 if (/^\{/.test(text)) { const o = JSON.parse(text); return Object.fromEntries(Object.entries(o).filter(([k, v]) => k in defaults && typeof v === 'string')); }
 const out = {}; let last;
 for (const raw of text.split(/\r?\n/)) {
  const line = raw.replace(/^[\s>*\-•]+/, '').replace(/\*\*/g, '').trim();
  if (!line) continue;
  const m = line.match(/^([^:]{2,40}):\s*(.*)$/);
  const k = m && labelKey.get(m[1].trim().toLowerCase());
  if (k) { out[k] = m[2].replace(/^\((.*)\)$/, '').trim(); last = k; }
  else if (last) out[last] = (out[last] ? out[last] + '\n' : '') + line;  // value carried onto the next line
 }
 if (out.deadline && !/^\d{4}-\d{2}-\d{2}$/.test(out.deadline)) {
  const d = new Date(out.deadline);
  out.deadline = isNaN(d) ? '' : new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
 }
 if (out.url && !/^https?:\/\//i.test(out.url)) out.url = '';
 return out;
}
$('paste-role').onclick = () => { $('record-text').value = ''; $('paste-url').value = ''; $('paste-error').textContent = ''; $('copy-msg').textContent = ''; $('paste-dialog').showModal(); loadJobs(); };
$('manual').onclick = () => { $('paste-dialog').close(); openEditor(); };
$('copy-prompt').onclick = async () => {
 try { await navigator.clipboard.writeText(prompt); $('copy-msg').textContent = 'Copied. Paste it into your AI chat with the job advert.'; }
 catch { $('ai-prompt').select(); $('copy-msg').textContent = 'Select the text above and copy it.'; }
};
$('paste-form').onsubmit = async e => {
 e.preventDefault();
 const text = $('record-text').value.trim(), link = $('paste-url').value.trim();
 if (!text && !link) { $('paste-error').textContent = 'Paste the job advert, or a job link.'; return; }
 const jobs = await loadJobs();
 let draft = {};
 try { draft = text ? (looksLikeAiReply(text) ? parseReply(text) : readAdvert(text, jobs)) : {}; }
 catch { $('paste-error').textContent = "We couldn't read that. Try pasting the advert text again."; return; }
 if (link) {
  draft.url = /^https?:\/\//i.test(link) ? link : 'https://' + link;
  const hit = jobs.find(j => cleanUrl(j.u) === cleanUrl(draft.url));
  if (hit) Object.assign(draft, {title: hit.t, employer: hit.c, location: draft.location || hit.l});
  else if (!text) { $('paste-error').textContent = "We don't list that job, so paste the advert text too and we'll fill in the rest."; return; }
 }
 $('paste-dialog').close();
 openEditor(undefined, draft);
 const missing = ['title', 'employer'].filter(k => !draft[k]).map(k => k === 'title' ? 'role title' : 'company');
 $('notice').textContent = (duplicates({...defaults, ...draft, id: ''}).length ? 'You may already be tracking this role. ' : '') +
  (missing.length ? 'We couldn\'t find the ' + missing.join(' or ') + ', please add it. ' : '') + 'Check the details, then save.';
};

// ---------- buttons, backup

$('results').onclick = e => { if (e.target.dataset.edit) openEditor(e.target.dataset.edit); };
document.querySelectorAll('[data-close]').forEach(b => b.onclick = () => $(b.dataset.close).close());
$('export').onclick = () => {
 const url = URL.createObjectURL(new Blob([JSON.stringify(rows, null, 2)], {type: 'application/json'}));
 const a = document.createElement('a'); a.href = url; a.download = 'sponsor-scout-applications-' + today() + '.json'; a.click();
 setTimeout(() => URL.revokeObjectURL(url), 1000);
};
$('import').onclick = () => $('file').click();
$('file').onchange = async e => {
 const file = e.target.files[0]; e.target.value = ''; if (!file) return;
 try {
  const data = JSON.parse(await file.text());
  if (!Array.isArray(data) || data.some(r => !r || typeof r.id !== 'string' || !r.id)) throw Error();
  const incoming = data.map(migrate).map(r => ({...defaults, ...r}));
  if (confirm('Replace your ' + rows.length + ' current roles with ' + incoming.length + ' from the backup?')) persist(incoming);
 } catch { alert("This file couldn't be restored. Choose a backup exported from this tracker."); }
};
render();

// "+ Track" on a Sponsor Scout job card opens here with the role filled in
(function addFromLink() {
 const p = new URLSearchParams(location.search);
 if (p.get('add') !== '1') return;
 history.replaceState(null, '', location.pathname);
 const draft = {employer: p.get('employer') || '', title: p.get('title') || '', location: p.get('location') || '', url: p.get('url') || ''};
 const fit = p.get('fit'); if (/^(100|[1-9]?[0-9])$/.test(fit || '')) draft.fit = fit;
 const existing = duplicates({...defaults, ...draft, id: ''});
 if (existing.length) { openEditor(existing[0].id); $('notice').textContent = 'You are already tracking this role.'; return; }
 openEditor(undefined, draft);
 $('notice').textContent = 'Added from Sponsor Scout. The company holds a sponsor licence; ask the recruiter whether this role can be sponsored.';
})();
