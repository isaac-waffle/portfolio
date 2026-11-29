/* Detail panel: overview, fit & CV check, motivation letter editor, optional AI. */
const JR = window.JR;
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

let running = null; /* { abort, jobId, kind } while an AI request streams */

function fact(k, v, cls) {
  return `<div class="fact ${cls || ""}"><span class="k">${esc(k)}</span><span class="v">${esc(v || "—")}</span></div>`;
}
function checksHtml(checks) {
  return `<ul class="checks">${checks.map((c) => `<li class="${c.ok ? "ok" : "no"}"><span class="ico">${c.ok ? "✓" : "!"}</span>` +
    `<span>${esc(c.label)}${c.hint ? `<small>${esc(c.hint)}</small>` : ""}</span></li>`).join("")}</ul>`;
}
function chipList(items, cls) {
  return items.length ? `<div class="chips small">${items.map((s) => `<span class="chip ${cls}">${esc(s)}</span>`).join("")}</div>` : `<p class="status">None</p>`;
}

function sponsorFact(job) {
  const s = job.sponsor || {};
  if (s.status === "yes") return fact("IND sponsor", s.name || "Recognised", "good");
  if (s.status === "no") return fact("IND sponsor", "Not on the register", "bad");
  return fact("IND sponsor", "Check the register", "warn");
}

function overview(st, job) {
  const sal = JR.salaryVerdict(job, st.route, st.data.thresholds);
  const salCls = { ok: "good", low: "bad", unknown: "warn", na: "" }[sal.status];
  const f = JR.fit(job, st.cvSkills);
  const skills = st.cvSkills.length
    ? chipList(f.matched, "good") + (f.missing.length ? `<p class="status">Not in your CV yet:</p>${chipList(f.missing, "")}` : "")
    : chipList(job.skills || [], "acc");
  return `<div class="facts">${sponsorFact(job)}${fact("Salary vs threshold", sal.text, salCls)}
      ${fact("Language", job.dutch_required ? "Dutch required" : "English works", job.dutch_required ? "bad" : "good")}
      ${fact("Role", [job.family, job.level].filter(Boolean).join(" · "))}
      ${fact("Where", [job.city, job.workplace].filter(Boolean).join(" · "))}${fact("Posted", job.posted)}</div>
    <div class="sec"><h3>Skills in this posting</h3>${skills}</div>
    <div class="sec"><h3>Posting</h3><div class="posting">${esc(job.text || "No description saved.")}</div></div>`;
}

function aiButton(st, kind, label) {
  const busy = running && running.kind === kind;
  return `<button class="btn small" type="button" data-act="ai" data-kind="${kind}"${running && !busy ? " disabled" : ""}>${busy ? "Writing…" : esc(label)}</button>`;
}
function aiHint(st) {
  return st.key ? "" : `<p class="status">AI is optional. <button class="linkish" type="button" data-act="ai-settings">Add your Anthropic key</button> to use it.</p>`;
}

function fitTab(st, job) {
  if (!st.cv) {
    return `<div class="nudge">Add your CV to see how well it matches this posting and what to change.
      <div class="row" style="margin-top:8px"><button class="btn primary small" type="button" data-act="cv">Add my CV</button></div></div>`;
  }
  const r = JR.cvChecks(st.cv, job, st.lex), f = JR.fit(job, r.skills);
  const aiText = (st.aiCv || {})[job.id] || "";
  return `<div class="two"><div class="sec"><h3>Fit ${f.score == null ? "" : `· ${f.score}/100`}</h3>
      <p class="status">Matched</p>${chipList(r.matched, "good")}<p class="status">Missing</p>${chipList(r.missing, "")}</div>
      <div class="sec"><h3>CV check</h3>${checksHtml(r.checks)}</div></div>
    <div class="sec"><h3>Tailor the CV with AI</h3>
      <div class="row">${aiButton(st, "cv", "Suggest CV edits for this job")}${running && running.kind === "cv" ? `<button class="btn small ghost" type="button" data-act="stop">Stop</button>` : ""}</div>
      ${aiHint(st)}<p class="status" id="aiStatus-cv"></p>
      ${aiText ? `<pre class="ai-out" id="aiOut-cv">${esc(aiText)}</pre>` : `<pre class="ai-out" id="aiOut-cv" hidden></pre>`}</div>`;
}

function letterTab(st, job) {
  const text = st.letters[job.id] || "";
  return `<div class="sec"><div class="row">
      <button class="btn small" type="button" data-act="tpl">${text ? "Replace with template" : "Start from template"}</button>
      ${aiButton(st, "letter", "Draft with AI")}${aiButton(st, "improve", "Improve with AI")}
      ${running && running.kind !== "cv" ? `<button class="btn small ghost" type="button" data-act="stop">Stop</button>` : ""}
      <span style="flex:1"></span>
      <button class="btn small" type="button" data-act="copy"${text ? "" : " disabled"}>Copy</button>
      <button class="btn small" type="button" data-act="pdf"${text ? "" : " disabled"}>Download PDF</button></div>
      ${aiHint(st)}<p class="status" id="aiStatus-letter"></p>
      <textarea class="editor" id="letter" aria-label="Motivation letter" placeholder="Write here, start from the template, or draft with AI.">${esc(text)}</textarea></div>
    <div class="sec"><h3>Letter check</h3><div id="letterChecks">${checksHtml(JR.letterChecks(text, job, st.cvSkills))}</div></div>`;
}

export function renderDetail(el, st) {
  const job = st.allJobs.find((j) => j.id === st.selected);
  if (!job) { el.innerHTML = `<div class="empty">Pick a job on the left.</div>`; return; }
  const tabs = [["overview", "Overview"], ["fit", "Fit & CV"], ["letter", "Motivation letter"]];
  const body = st.tab === "fit" ? fitTab(st, job) : st.tab === "letter" ? letterTab(st, job) : overview(st, job);
  el.innerHTML = `<div class="d-head"><h2>${esc(job.title)}</h2><div class="sub">${esc(job.company)}${job.city ? " · " + esc(job.city) : ""}${job.custom ? " · pasted by you" : ""}</div></div>
    <div class="actions">${JR.safeUrl(job.url) ? `<a class="btn primary" href="${esc(JR.safeUrl(job.url))}" target="_blank" rel="noopener">Open posting and apply ↗</a>` : ""}
      ${job.custom ? `<button class="btn ghost danger small" type="button" data-act="drop">Remove pasted job</button>` : ""}</div>
    <div class="tabs" role="tablist">${tabs.map(([k, l]) => `<button class="tab" type="button" role="tab" data-tab="${k}" aria-selected="${st.tab === k}">${l}</button>`).join("")}</div>
    ${body}`;
}

function download(bytes, name) {
  const url = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function runAi(api, kind, job) {
  const st = api.get();
  if (!st.key) { api.openAi(); return; }
  if (kind !== "letter" && kind !== "cv" && !(st.letters[job.id] || "").trim()) { api.toast("Write or draft a letter first"); return; }
  if (!st.cv) { api.toast("Add your CV first so the AI has facts to work with"); api.openCv(); return; }
  if (running) return;
  const target = kind === "cv" ? "cv" : "letter";
  running = { abort: () => {}, jobId: job.id, kind }; /* claim the slot before any await so a double-click cannot start two requests */
  const { streamText } = await import("./ai.js");
  const prompt = JR.buildPrompt(kind, { job, cv: st.cv, letter: st.letters[job.id] || "" });
  const before = st.letters[job.id] || "";
  const handle = streamText({ apiKey: st.key, model: st.ai.model, system: prompt.system, user: prompt.user,
    onText: (t) => {
      const out = document.getElementById(target === "cv" ? "aiOut-cv" : "letter");
      if (!out) return;
      if (target === "cv") { out.hidden = false; out.textContent = t; } else { out.value = t; }
    } });
  running = { abort: handle.abort, jobId: job.id, kind };
  api.rerender();
  try {
    const text = await handle.done;
    if (target === "cv") api.update({ aiCv: { ...(api.get().aiCv || {}), [job.id]: text } });
    else api.saveLetter(job.id, text);
    api.toast(target === "cv" ? "Suggestions ready" : "Letter ready: review every line");
  } catch (err) {
    if (target === "letter") api.saveLetter(job.id, before);
    running = null; api.rerender();
    const s = document.getElementById("aiStatus-" + target);
    if (s) { s.textContent = err.message; s.className = "status err"; }
    return;
  }
  running = null; api.rerender();
}

export function bindDetail(el, api) {
  el.addEventListener("click", (e) => {
    const tab = e.target.closest("[data-tab]");
    if (tab) { api.update({ tab: tab.dataset.tab }); return; }
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    const st = api.get(), job = st.allJobs.find((j) => j.id === st.selected);
    if (!job) return;
    const act = btn.dataset.act;
    if (act === "cv") api.openCv();
    else if (act === "ai-settings") api.openAi();
    else if (act === "drop") api.dropCustom(job.id);
    else if (act === "stop" && running) running.abort();
    else if (act === "ai") runAi(api, btn.dataset.kind, job);
    else if (act === "tpl") {
      if ((st.letters[job.id] || "").trim() && !window.confirm("Replace your current letter with the template?")) return;
      api.saveLetter(job.id, JR.letterTemplate(job, st.cvSkills, st.route)); api.rerender();
    } else if (act === "copy") {
      navigator.clipboard.writeText(st.letters[job.id] || "").then(() => api.toast("Copied"), () => api.toast("Copy failed: select the text instead"));
    } else if (act === "pdf") {
      const name = ("Motivation letter " + job.company + " " + job.title).replace(/[^\w -]+/g, "").trim().replace(/\s+/g, "-") + ".pdf";
      download(window.JRPdf.textToPdf(st.letters[job.id] || "", { title: "Motivation letter: " + job.title }), name);
    }
  });
  el.addEventListener("input", (e) => {
    if (e.target.id !== "letter" || running) return;
    const st = api.get(), job = st.allJobs.find((j) => j.id === st.selected), value = e.target.value;
    const box = document.getElementById("letterChecks");
    if (job && box) box.innerHTML = checksHtml(JR.letterChecks(value, job, st.cvSkills));
    el.querySelectorAll('[data-act="copy"],[data-act="pdf"]').forEach((b) => { b.disabled = !value.trim(); });
    if (job) api.saveLetter(job.id, value);
  });
}

export function isRunning() { return !!running; }
