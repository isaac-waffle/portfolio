/* NL Data Job Radar: data loading, state, list, filters and dialogs. */
import * as store from "./store.js";
import { renderDetail, bindDetail, isRunning } from "./detail.js";
import { readCvFile } from "./cvfile.js";
import { MODELS } from "./ai.js";

const JR = window.JR;
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const qs = new URLSearchParams(location.search);
const DEFAULT_LIVE = "https://raw.githubusercontent.com/isaac-waffle/portfolio/jobradar-data/jobs.json";
/* ?data= may only point at a same-origin path (local builds) or this repo's raw files, never another site. */
const LIVE = ((d) => d && (/^\/[^/]|^\.{1,2}\//.test(d) || d.startsWith("https://raw.githubusercontent.com/isaac-waffle/")) ? d : DEFAULT_LIVE)(qs.get("data"));
const SAMPLE = "../data/jobradar-sample.json";
const LEX_URL = "../data/jobradar-skills.json";
const FAMILIES = ["All", "Analytics", "Engineering", "Science", "ML / AI", "Other"];
const LEVELS = ["All", "Intern", "Junior", "Mid", "Senior", "Lead"];
const DEFAULT_FILTERS = { q: "", family: "All", level: "All", sponsorOnly: true, hideDutch: false, hideLow: false, sort: "fit" };

let state = {
  data: null, lex: [], allJobs: [], selected: null, tab: "overview", aiCv: {}, sample: false,
  cv: store.load("cv", ""), cvSkills: [], custom: store.load("custom", []), letters: store.load("letters", {}),
  route: store.load("route", "under30"), ai: store.load("ai", { model: MODELS[0].id }), key: store.loadKey(),
  filters: { ...DEFAULT_FILTERS, ...store.load("filters", {}) }
};

function update(patch) { state = { ...state, ...patch }; render(); }
function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(toast.timer); toast.timer = setTimeout(() => { t.hidden = true; }, 2600);
}
function withJobs(s) { return { ...s, allJobs: s.custom.concat(s.data ? s.data.jobs : []) }; }

/* ---------- rendering ---------- */
function visibleJobs() {
  const f = state.filters;
  const list = JR.filterJobs(state.allJobs, { ...f, route: state.route, thresholds: state.data.thresholds });
  return JR.sortJobs(list, f.sort, state.cvSkills);
}

function scoreRing(job) {
  const s = JR.fit(job, state.cvSkills).score;
  if (s == null) return `<span class="score none" style="--p:0;--c:var(--line)"><span>${state.cv ? "n/a" : "CV?"}</span></span>`;
  const c = s >= 70 ? "var(--good)" : s >= 45 ? "var(--sun)" : "var(--warn)";
  return `<span class="score" style="--p:${s};--c:${c}"><span>${s}</span></span>`;
}

function rowHtml(job) {
  const sal = JR.salaryVerdict(job, state.route, state.data.thresholds);
  const chips = [
    job.sponsor.status === "yes" ? `<span class="chip good">IND sponsor</span>` : job.sponsor.status === "no" ? `<span class="chip bad">Not a sponsor</span>` : `<span class="chip warn">Sponsor?</span>`,
    sal.status === "ok" ? `<span class="chip good">Pay OK</span>` : sal.status === "low" ? `<span class="chip bad">Pay below threshold</span>` : "",
    job.dutch_required ? `<span class="chip bad">Dutch</span>` : "",
    `<span class="chip">${esc(job.family)}</span>`, job.level !== "Mid" ? `<span class="chip">${esc(job.level)}</span>` : "",
    state.letters[job.id] ? `<span class="chip acc">Letter</span>` : "", job.custom ? `<span class="chip acc">Pasted</span>` : ""
  ].join("");
  return `<button class="row-job" type="button" data-id="${esc(job.id)}" aria-current="${job.id === state.selected}">${scoreRing(job)}
    <span style="min-width:0"><span class="t">${esc(job.title)}</span><span class="c">${esc(job.company)}${job.city ? " · " + esc(job.city) : ""}</span>
    <span class="chips">${chips}</span></span></button>`;
}

function renderList() {
  const list = visibleJobs();
  $("#count").textContent = `${list.length} of ${state.allJobs.length} roles` + (state.cv ? " · scored against your CV" : "");
  $("#rows").innerHTML = list.length ? list.map(rowHtml).join("")
    : `<div class="empty">No roles match these filters. Try unticking a filter or <button class="linkish" type="button" data-act="paste">paste a job</button>.</div>`;
  return list;
}

function renderBar() {
  $("#cvBtn").textContent = state.cv ? `My CV · ${state.cvSkills.length} skills` : "Add my CV";
  $("#cvBtn").classList.toggle("on", !!state.cv);
  $("#aiBtn").textContent = state.key ? "AI: your key" : "AI: off";
  $("#aiBtn").classList.toggle("on", !!state.key);
  $("#fam").innerHTML = FAMILIES.map((f) => `<button class="chip" type="button" data-f="${esc(f)}" aria-pressed="${state.filters.family === f}">${esc(f)}</button>`).join("");
}

function render() {
  if (!state.data) return;
  renderBar();
  const list = renderList();
  if (!state.allJobs.some((j) => j.id === state.selected) && list.length) state = { ...state, selected: list[0].id };
  renderDetail($("#detail"), state);
}

function renderMeta() {
  const d = state.data, companies = new Set(d.jobs.map((j) => j.company)).size;
  const when = d.generated_at ? new Date(d.generated_at.replace("Z", ":00Z")) : null;
  $("#meta").textContent = `${d.jobs.length} roles · ${companies} companies · updated ` +
    (when && !isNaN(when) ? when.toLocaleDateString("en-GB", { day: "numeric", month: "short" }) : "recently") + (state.sample ? " (bundled snapshot)" : "");
  const boards = (d.sources || []).length;
  $("#sourcesLine").textContent = `Jobs come from the public job boards of ${boards} employers with a Dutch office, refreshed daily. Data roles only.`;
}

/* ---------- controls ---------- */
function initControls() {
  $("#route").innerHTML = Object.entries(JR.ROUTES).map(([k, l]) => {
    const th = Number(state.data.thresholds[k]);
    return `<option value="${k}"${k === state.route ? " selected" : ""}>${esc(l)}${th ? ` · €${th.toLocaleString("en-US")}/month` : ""}</option>`;
  }).join("");
  $("#level").innerHTML = LEVELS.map((l) => `<option${l === state.filters.level ? " selected" : ""}>${l}</option>`).join("");
  $("#sort").value = state.filters.sort;
  $("#q").value = state.filters.q;
  ["sponsorOnly", "hideDutch", "hideLow"].forEach((k) => { $("#" + k).checked = !!state.filters[k]; });

  const setFilter = (patch) => { const filters = { ...state.filters, ...patch }; store.save("filters", filters); update({ filters }); };
  $("#route").addEventListener("change", (e) => { store.save("route", e.target.value); update({ route: e.target.value }); });
  $("#level").addEventListener("change", (e) => setFilter({ level: e.target.value }));
  $("#sort").addEventListener("change", (e) => setFilter({ sort: e.target.value }));
  $("#q").addEventListener("input", (e) => setFilter({ q: e.target.value }));
  ["sponsorOnly", "hideDutch", "hideLow"].forEach((k) => $("#" + k).addEventListener("change", (e) => setFilter({ [k]: e.target.checked })));
  $("#fam").addEventListener("click", (e) => { const b = e.target.closest("[data-f]"); if (b) setFilter({ family: b.dataset.f }); });
  $("#rows").addEventListener("click", (e) => {
    if (e.target.closest('[data-act="paste"]')) { openPaste(); return; }
    const r = e.target.closest(".row-job"); if (!r || isRunning()) return;
    update({ selected: r.dataset.id });
    if (window.matchMedia("(max-width: 920px)").matches) $("#detail").scrollIntoView({ behavior: "smooth", block: "start" });
    else $("#detail").scrollTop = 0;
  });
  $("#cvBtn").addEventListener("click", openCv);
  $("#pasteBtn").addEventListener("click", openPaste);
  $("#aiBtn").addEventListener("click", openAi);
  $("#wipe").addEventListener("click", () => {
    if (!window.confirm("Delete your CV, letters, pasted jobs and API key from this browser?")) return;
    store.clearAll();
    update(withJobs({ ...state, cv: "", cvSkills: [], letters: {}, custom: [], key: "", aiCv: {} }));
    toast("Deleted everything this page stored");
  });
}

/* ---------- dialogs ---------- */
function openCv() {
  $("#cvText").value = state.cv; $("#cvStatus").textContent = ""; $("#cvFile").value = "";
  previewCvSkills(); $("#cvDlg").showModal();
}
function previewCvSkills() {
  const skills = JR.cvSkills($("#cvText").value, state.lex);
  $("#cvSkills").innerHTML = skills.map((s) => `<span class="chip acc">${esc(s)}</span>`).join("") || `<span class="status">Skills we recognise will appear here.</span>`;
}
function setCv(text) {
  store.save("cv", text);
  update({ cv: text, cvSkills: JR.cvSkills(text, state.lex), filters: { ...state.filters, sort: text ? state.filters.sort : "new" } });
}
function initCvDialog() {
  $("#cvText").addEventListener("input", previewCvSkills);
  $("#cvFile").addEventListener("change", async (e) => {
    const s = $("#cvStatus"); s.className = "status"; s.textContent = "Reading…";
    try { $("#cvText").value = await readCvFile(e.target.files[0]); s.textContent = "Loaded. Check the text, then save."; previewCvSkills(); }
    catch (err) { s.className = "status err"; s.textContent = err.message; }
  });
  $("#cvDlg").addEventListener("close", () => {
    if ($("#cvDlg").returnValue !== "save") return;
    setCv($("#cvText").value.trim().slice(0, 20000));
    toast(state.cv ? `CV saved in this browser · ${state.cvSkills.length} skills found` : "CV removed");
  });
  $("#cvClear").addEventListener("click", () => { $("#cvText").value = ""; previewCvSkills(); });
}

function openPaste() { ["#pTitle", "#pCompany", "#pText"].forEach((s) => { $(s).value = ""; }); $("#pasteDlg").showModal(); }
function initPasteDialog() {
  $("#pasteDlg").addEventListener("close", () => {
    if ($("#pasteDlg").returnValue !== "add") return;
    const job = JR.customJob({ title: $("#pTitle").value.slice(0, 140), company: $("#pCompany").value.slice(0, 100), text: $("#pText").value.slice(0, 15000) }, state.lex);
    const custom = [job].concat(state.custom.filter((j) => j.id !== job.id)).slice(0, 20);
    store.save("custom", custom);
    update(withJobs({ ...state, custom, selected: job.id, tab: "fit", filters: { ...state.filters, sponsorOnly: false, family: "All", q: "" } }));
    $("#sponsorOnly").checked = false; $("#q").value = "";
    toast("Job added. It stays in this browser.");
  });
}

function openAi() {
  $("#aiKey").value = state.key; $("#aiRemember").checked = !!store.load("key", null, true);
  $("#aiModel").innerHTML = MODELS.map((m) => `<option value="${m.id}"${m.id === state.ai.model ? " selected" : ""}>${esc(m.label)}</option>`).join("");
  $("#aiDlg").showModal();
}
function initAiDialog() {
  $("#aiDlg").addEventListener("close", () => {
    if ($("#aiDlg").returnValue !== "save") return;
    const key = $("#aiKey").value.trim();
    if (key && !/^sk-ant-/.test(key)) { toast("That does not look like an Anthropic key (sk-ant-…)"); return; }
    store.saveKey(key, $("#aiRemember").checked);
    const ai = { model: $("#aiModel").value };
    store.save("ai", ai);
    update({ key, ai });
    toast(key ? "Key saved in this browser only" : "AI turned off");
  });
  $("#aiForget").addEventListener("click", () => { store.saveKey("", false); $("#aiKey").value = ""; update({ key: "" }); toast("Key forgotten"); });
}

/* ---------- boot ---------- */
async function getJson(url) {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(url + " → HTTP " + r.status);
  return r.json();
}

async function boot() {
  try {
    const [lexData, live] = await Promise.all([getJson(LEX_URL), getJson(LIVE).catch(() => null)]);
    const data = live && Array.isArray(live.jobs) && live.jobs.length ? live : await getJson(SAMPLE);
    const lex = JR.compileLexicon(lexData);
    state = withJobs({ ...state, data, lex, sample: data !== live, cvSkills: JR.cvSkills(state.cv, lex) });
    renderMeta(); initControls(); initCvDialog(); initPasteDialog(); initAiDialog();
    bindDetail($("#detail"), {
      get: () => state, update, toast, rerender: render, openCv, openAi,
      saveLetter: (id, text) => { const letters = { ...state.letters, [id]: text }; store.save("letters", letters); state = { ...state, letters }; },
      dropCustom: (id) => { const custom = state.custom.filter((j) => j.id !== id); store.save("custom", custom); update(withJobs({ ...state, custom, selected: null })); }
    });
    render();
  } catch (err) {
    $("#meta").textContent = "Could not load jobs";
    $("#rows").innerHTML = `<div class="empty">Could not load the job list (${esc(err.message)}). Try again later.</div>`;
  }
}

boot();
