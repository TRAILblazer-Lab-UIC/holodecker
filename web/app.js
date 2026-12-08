// Holosmith front-end: projects, viewer, chat, status, export.
import { Viewer } from "/viewer.js";
import { openSettings } from "/settings.js";
import * as Refs from "/references.js";
import * as Session from "/session.js";
import * as Tools from "/tools.js";

const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
export const api = async (path, opts = {}) => {
  const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts,
    body: opts.body && typeof opts.body !== "string" && !(opts.body instanceof FormData) ? JSON.stringify(opts.body) : opts.body });
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch {} throw new Error(m); }
  const ct = r.headers.get("content-type") || "";
  return ct.includes("json") ? r.json() : r;
};
export function toast(msg, err = false) {
  const t = $("#toast"); t.textContent = msg; t.className = err ? "err" : ""; t.classList.remove("hidden");
  clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.add("hidden"), err ? 6000 : 2800);
}
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// ---------------------------------------------------------------- state
const st = { projects: [], cur: null, meta: null, versions: [], chat: [], settings: null, status: null,
  viewVer: null, busy: null, images: [], live: null };
export const state = st;
const viewer = new Viewer($("#viewer"));
window.holosmith = { viewer, state: st };   // automation hooks (docs screenshots, tests) are added below

// ---------------------------------------------------------------- markdown (small, safe)
export function parseQuestions(src) {
  const m = String(src || "").match(/```questions\s*\n([\s\S]*?)```/);
  if (!m) return null;
  try { const q = JSON.parse(m[1]); return Array.isArray(q) && q.length ? q : null; } catch { return null; }
}

export function mdRender(src) { return md(src); }

function md(src) {
  const blocks = [];
  src = String(src || "").replace(/```questions\s*\n([\s\S]*?)(```|$)/g, (_, body) => {
    let items = "";
    try { items = JSON.parse(body).map(q => `<li>${esc(q.q)} <span>(${esc((q.options || []).join(" / "))})</span></li>`).join(""); }
    catch { items = "<li><i>questions loading…</i></li>"; }
    blocks.push(`<ol class="qlist">${items}</ol>`);
    return `\u0000${blocks.length - 1}\u0000`;
  });
  src = String(src || "").replace(/```([^\n]*)\n([\s\S]*?)(```|$)/g, (_, info, code) => {
    blocks.push(`<pre><code>${esc(code)}</code></pre>${info.includes("path=") ? `<span class="tool">${esc(info.split("path=")[1])}</span>` : ""}`);
    return `\u0000${blocks.length - 1}\u0000`;
  });
  let h = esc(src)
    .replace(/^#{1,4} (.*)$/gm, "<h3>$1</h3>")
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
    .replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<i>$2</i>")
    .replace(/`([^`\n]+)`/g, "<code>$1</code>");
  // tables
  h = h.replace(/((?:^\|.*\|\s*$\n?)+)/gm, tbl => {
    const rows = tbl.trim().split("\n").filter(r => !/^\|\s*-/.test(r));
    return "<table>" + rows.map(r => "<tr>" + r.slice(1, -1).split("|").map(c => `<td>${c.trim()}</td>`).join("") + "</tr>").join("") + "</table>";
  });
  h = h.replace(/((?:^\s*[-*] .*\n?)+)/gm, l => "<ul>" + l.trim().split("\n").map(x => `<li>${x.replace(/^\s*[-*] /, "")}</li>`).join("") + "</ul>")
       .replace(/((?:^\s*\d+\. .*\n?)+)/gm, l => "<ol>" + l.trim().split("\n").map(x => `<li>${x.replace(/^\s*\d+\. /, "")}</li>`).join("") + "</ol>");
  h = h.split(/\n{2,}/).map(p => /^\s*<(h3|ul|ol|table|pre)/.test(p) || p.includes("\u0000") ? p : `<p>${p.replace(/\n/g, "<br>")}</p>`).join("");
  return h.replace(/\u0000(\d+)\u0000/g, (_, i) => blocks[+i]);
}

// ---------------------------------------------------------------- projects
async function loadProjects() {
  st.projects = await api("/api/projects");
  const sel = $("#projSelect");
  sel.innerHTML = st.projects.map(p => `<option value="${p.id}">${esc(p.title)}</option>`).join("") || "<option>(no projects)</option>";
  if (st.cur) sel.value = st.cur;
}

async function openProject(id, { keepView = false } = {}) {
  if (!id) return;
  st.cur = id; localStorage.setItem("hs.project", id);
  const d = await api(`/api/projects/${id}`);
  st.meta = d.meta; st.versions = d.versions; st.chat = d.chat; st.busy = d.busy;
  setPhase(d.meta.phase || (d.versions.length ? "iterate" : "plan"), false);
  $("#projSelect").value = id;
  $("#chatTitle").textContent = d.meta.title;
  st.baseTitle = `${st.demo ? "[Demo] " : ""}${d.meta.title} · Holosmith`;
  document.title = st.baseTitle;
  renderVersions();
  renderChat();
  Tools.onProjectOpen();
  Session.setProject(d);
  setBusy(d.busy);
  Refs.onProjectOpen();
  const latest = st.versions[st.versions.length - 1];
  if (latest) await showVersion(latest.version, keepView);
  else { viewer.clear(); $("#empty").classList.remove("hidden"); fillInfo(null); }
}

function renderVersions() {
  const opts = st.versions.slice().reverse().map(v =>
    `<option value="${v.version}">v${v.version}${v.draft ? " (draft)" : ""}</option>`).join("");
  $("#verSelect").innerHTML = opts || "<option value=''>none</option>";
  $("#cmpSelect").innerHTML = `<option value="">Compare…</option>` + opts;
  $("#exVer").innerHTML = opts;
  if (st.viewVer) $("#verSelect").value = st.viewVer;
}

function fillInfo(v, loaded) {
  const pr = printer();
  $("#iPrinter").textContent = pr ? `${pr.name} (${pr.volume.join("×")})` : "–";
  if (!v) { ["#iSize", "#iFit", "#iWt", "#iTris"].forEach(s => $(s).textContent = "–"); $("#iNote").textContent = ""; return; }
  const s = loaded ? loaded.size : null;
  $("#iSize").textContent = Tools.fmtSize(s ? [s.x, s.y, s.z] : v.size_mm);
  $("#iFit").textContent = viewer.fits ? "yes" : "NO"; $("#iFit").className = viewer.fits ? "ok-t" : "bad-t";
  $("#iWt").textContent = v.watertight ? "yes" : "NO"; $("#iWt").className = v.watertight ? "ok-t" : "bad-t";
  $("#iTris").textContent = (v.tris || 0).toLocaleString();
  $("#iNote").textContent = `v${v.version}${v.draft ? " · draft" : ""} · ${v.built || ""} · ${v.note || ""}`;
}

async function showVersion(num, keepView = false) {
  const v = st.versions.find(x => x.version === +num); if (!v) return;
  const first = !viewer.mesh;
  st.viewVer = v.version; $("#verSelect").value = v.version;
  viewer.faceTarget = v.face_target;
  const loaded = await viewer.load(`/api/projects/${st.cur}/stl/${v.file}?t=${Date.now()}`);
  $("#empty").classList.add("hidden");
  fillInfo(v, loaded);
  Tools.onVersionShown(v);
  if (first || !keepView) viewer.setView("iso");
}

// ---------------------------------------------------------------- chat
function msgEl(m) {
  const div = document.createElement("div");
  div.className = `msg ${m.role}${m.kind ? " " + m.kind : ""}${m.queued ? " queued" : ""}`;
  if (m.role === "user") {
    div.textContent = m.text;
    if (m.images) div.insertAdjacentHTML("beforeend", `<div class="hint">📎 ${m.images} image(s)</div>`);
  } else if (m.role === "assistant") {
    const who = m.provider === "claude" ? "Claude" : `${m.provider || "AI"}${m.model ? " · " + m.model : ""}`;
    div.innerHTML = `<div class="meta"><span>${esc(who)}</span>${m.version ? `<button type="button" class="ver" data-ver="${m.version}" aria-label="Show version ${m.version} in the viewer">→ v${m.version}</button>` : ""}${m.cost_usd ? `<span>$${(+m.cost_usd).toFixed(3)}</span>` : ""}</div><div class="body">${md(m.text)}</div>`;
  } else div.textContent = m.text;
  return div;
}

function renderChat() {
  const box = $("#msgs"); box.innerHTML = "";
  if (!st.chat.length) box.innerHTML = `<div class="msg system">Plan mode: describe the model you want. The AI will ask questions before building anything. Example: “a cute low-poly fox sitting on a book, 60 mm tall”.</div>`;
  st.chat.forEach(m => box.appendChild(msgEl(m)));
  const lastA = [...st.chat].reverse().find(m => m.role === "assistant");
  const lastEl = [...box.querySelectorAll(".msg.assistant")].pop();
  if (st.phase === "plan" && lastA && lastEl && st.chat[st.chat.length - 1] === lastA) {
    const qs = parseQuestions(lastA.text);
    if (qs) lastEl.appendChild(questionForm(qs));
  }
  box.scrollTop = box.scrollHeight;
}

function questionForm(qs) {
  const form = document.createElement("div");
  form.className = "qform";
  const sel = qs.map(() => new Set());
  form.innerHTML = qs.map((q, i) => `<div data-q="${i}"><div class="q">${i + 1}. ${esc(q.q)} ${q.multi ? "<small>(pick any)</small>" : ""}</div>
    <div class="opts" role="group" aria-label="${esc(q.q)}">${(q.options || []).map((o, j) => `<button type="button" class="opt" data-o="${j}" aria-pressed="false">${esc(o)}</button>`).join("")}</div>
    <input class="other" aria-label="Other answer for question ${i + 1}" placeholder="Other / notes (optional)"></div>`).join("") +
    `<div class="qactions"><button class="primary" data-act="send">Send answers</button>
     <span class="hint">Tick “Ask me more questions” below for another round, or approve the plan when ready.</span></div>`;
  form.querySelectorAll(".opt").forEach(b => b.onclick = () => {
    const qi = +b.closest("[data-q]").dataset.q, oj = +b.dataset.o, q = qs[qi];
    if (!q.multi) { sel[qi].clear(); b.parentElement.querySelectorAll(".opt").forEach(x => { x.classList.remove("sel"); x.setAttribute("aria-pressed", "false"); }); }
    sel[qi].has(oj) ? sel[qi].delete(oj) : sel[qi].add(oj);
    b.classList.toggle("sel", sel[qi].has(oj)); b.setAttribute("aria-pressed", String(sel[qi].has(oj)));
  });
  st.collectAnswers = () => qs.map((q, i) => {
    const picks = [...sel[i]].map(j => q.options[j]);
    const other = form.querySelectorAll(".other")[i].value.trim();
    const a = [...picks, ...(other ? [other] : [])].join("; ");
    return a ? `${i + 1}. ${q.q}\n   → ${a}` : null;
  }).filter(Boolean).join("\n");
  form.querySelector('[data-act="send"]').onclick = () => send();
  return form;
}

function liveBubble() {
  if (st.live) return st.live;
  const div = document.createElement("div");
  div.className = "msg assistant";
  div.innerHTML = `<div class="meta"><span class="who">${esc(providerLabel())}</span></div><div class="body typing"></div>`;
  $("#msgs").appendChild(div);
  st.live = { el: div, text: "", tools: [], thinking: "" };
  return st.live;
}

function renderLive() {
  const L = st.live; if (!L) return;
  const body = L.el.querySelector(".body");
  body.innerHTML = (L.thinking ? `<details class="think"><summary>thinking…</summary><pre>${esc(L.thinking.slice(-4000))}</pre></details>` : "")
    + L.tools.map(t => `<span class="tool">${esc(t)}</span>`).join("") + md(L.text);
  const box = $("#msgs");
  if (box.scrollHeight - box.scrollTop - box.clientHeight < 200) box.scrollTop = box.scrollHeight;
}

let liveRaf = 0;
const scheduleLive = () => { if (!liveRaf) liveRaf = requestAnimationFrame(() => { liveRaf = 0; renderLive(); }); };

async function send({ approve = false } = {}) {
  let text = $("#input").value.trim();
  const answers = st.phase === "plan" && st.collectAnswers ? st.collectAnswers() : "";
  if (answers) text = `My answers:\n${answers}` + (text ? `\n\nAlso: ${text}` : "");
  if ((!text && !approve) || !st.cur) return;
  if (!approve && /^(status|\?|\/status)$/i.test(text)) { $("#input").value = ""; return Session.statusCard(); }
  Session.askNotify();
  if (approve && st.busy) return toast("Still working: approve the plan when the current step finishes.", true);
  const willQueue = !!st.busy || (Session.session.paused?.reason === "limit" && Session.session.paused.provider === $("#provSel").value.split("|")[0]);
  const [provider, endpoint] = $("#provSel").value.split("|");
  const model = $("#modelSel").value || null;
  const images = st.images.slice();
  const more_questions = st.phase === "plan" && $("#moreQ").checked && !approve;
  $("#input").value = ""; st.images = []; renderThumbs(); st.collectAnswers = null;
  if (willQueue) {                        // AI busy (or waiting on its cap): the server queues it
    try {
      const r = await api(`/api/projects/${st.cur}/chat`, { method: "POST", body: { text, provider, endpoint, model, images, more_questions } });
      if (r.queued) toast(r.reason === "limit" ? "Queued: sent when the AI resumes" : "Queued: sent to the AI as soon as it's free");
      else { $("#moreQ").checked = false; setBusy("chat"); }
    } catch (e) { toast(e.message, true); }
    return;
  }
  const shown = approve ? (text ? text + "\n\n" : "") + "✅ Plan approved: render it." : text + (more_questions ? "\n\n(ask me more questions)" : "");
  st.chat.push({ role: "user", text: shown, images: images.length });
  $("#msgs").appendChild(msgEl(st.chat[st.chat.length - 1]));
  liveBubble(); renderLive();
  try {
    await api(`/api/projects/${st.cur}/chat`, { method: "POST", body: { text, provider, endpoint, model, images, more_questions, approve } });
    if (approve) setPhase("render");
    $("#moreQ").checked = false;
    setBusy("chat");
  } catch (e) { toast(e.message, true); st.live?.el.remove(); st.live = null; }
}

const PHASE_HINTS = {
  plan: "<b>Plan mode.</b> The AI asks questions first and won't build anything yet. Answer below, tick “Ask me more questions” for another round, then <b>Approve plan &amp; render</b>.",
  render: "<b>First render.</b> The approved plan is being turned into a model: code, draft build, self-review, full build.",
  iterate: "<b>Iterate.</b> Ask for changes; each build becomes a new version you can compare.",
};
function setPhase(phase, rerender = true) {
  st.phase = phase;
  document.body.classList.remove("phase-plan", "phase-render", "phase-iterate");
  document.body.classList.add("phase-" + phase);
  const order = ["plan", "render", "iterate"], idx = order.indexOf(phase);
  $$("#phaseBar .step").forEach(s => {
    const i = order.indexOf(s.dataset.phase);
    s.classList.toggle("active", i === idx); s.classList.toggle("done", i < idx);
  });
  $("#phaseHint").innerHTML = PHASE_HINTS[phase] || "";
  $("#input").placeholder = phase === "plan"
    ? "Describe what you want; the AI will ask questions before building…  (Enter to send)"
    : "Describe a change…  (Enter to send, Shift+Enter for newline, paste images)";
  $("#empty").textContent = phase === "plan"
    ? "Plan mode: answer the AI's questions in the chat. The first model renders after you approve the plan."
    : phase === "render" ? "Rendering the first model from your approved plan…" : "No model yet: describe what you want in the chat →";
  if (rerender) renderChat();
}

function setBusy(kind) {
  st.busy = kind;
  $("#btnStop").classList.toggle("hidden", !kind);
  $("#btnSend").textContent = kind ? "Queue" : "Send";
  $("#btnSend").title = kind ? "The AI is busy: your message waits and is sent when it's free. Type “status” for an instant update." : "";
  $("#btnBuild").disabled = !!kind; $("#btnApprove").disabled = !!kind;
  Tools.onBusyChange();
  renderChips();
}

// ---------------------------------------------------------------- providers / models
function providerLabel() {
  const o = $("#provSel").selectedOptions[0]; const m = $("#modelSel").value;
  return (o ? o.textContent : "AI") + (m ? ` · ${m}` : "");
}

export function printer() {
  const s = st.settings; if (!s) return null;
  return s.printers.find(p => p.id === s.active_printer) || s.printers[0];
}

const CLI_NAMES = { claude: "Claude Code", codex: "Codex CLI", gemini: "Gemini CLI", agy: "Antigravity CLI", copilot: "Copilot CLI" };
export function providerOptions({ visionHint = false } = {}) {
  const s = st.settings; if (!s) return "";
  const opts = [];
  const agents = st.status?.agents || [];
  for (const id of Object.keys(CLI_NAMES)) {
    const a = agents.find(x => x.id === id);
    if (id === "claude" || (a && a.installed && a.headless)) opts.push(`<option value="${id}">${CLI_NAMES[id]} (CLI)${a && a.logged_in === false ? " · sign in needed" : ""}</option>`);
  }
  for (const ep of s.ai.ollama.endpoints) opts.push(`<option value="ollama|${ep.id}">Ollama · ${esc(ep.name)}${visionHint ? " (vision model)" : ""}</option>`);
  if (s.ai.mlx?.enabled) opts.push(`<option value="mlx">${esc(s.ai.mlx.name || "MLX")}</option>`);
  if (s.ai.openai.enabled) opts.push(`<option value="openai">${esc(s.ai.openai.name || "OpenAI-compatible")}</option>`);
  return opts.join("");
}

function fillProviders() {
  const s = st.settings; if (!s) return;
  const prev = localStorage.getItem("hs.provider");
  $("#provSel").innerHTML = providerOptions();
  const def = s.ai.default_provider === "ollama" ? `ollama|${s.ai.ollama.active_endpoint}` : s.ai.default_provider;
  $("#provSel").value = [...$("#provSel").options].some(o => o.value === prev) ? prev : def;
  if (!$("#provSel").value) $("#provSel").selectedIndex = 0;
  fillModels();
}

function fillModels() {
  const s = st.settings, [prov, ep] = $("#provSel").value.split("|");
  const sel = $("#modelSel"); const prev = localStorage.getItem("hs.model." + $("#provSel").value);
  let opts = [], hint = "";
  if (prov === "claude") {
    opts = [["", `default${s.ai.claude.model ? " (" + s.ai.claude.model + ")" : ""}`], ["opus", "opus"], ["sonnet", "sonnet"], ["haiku", "haiku"]];
    const c = st.status?.claude;
    hint = c ? (c.connected ? `Claude Code ${c.version} · ${c.auth_method || "logged in"}` : "Claude CLI not connected") : "";
  } else if (CLI_NAMES[prov]) {
    const a = st.status?.agents?.find(x => x.id === prov);
    const m = s.ai.agents?.[prov]?.model || "";
    opts = [["", m ? `default (${m})` : "CLI default model"]];
    hint = a ? `${a.name} ${a.version || ""} · ${a.logged_in === false ? "not signed in" : a.logged_in ? "signed in" : "sign-in unknown"}` : "";
  } else if (prov === "mlx") {
    const m = st.status?.mlx;
    opts = (m?.models?.length ? m.models : [s.ai.mlx.model]).map(x => [x, x]);
    hint = m ? (m.online ? `MLX server online · ${m.url}` : `MLX server offline (${m.url}); start mlx_lm.server`) : "";
  } else if (prov === "ollama") {
    const es = st.status?.ollama?.find(e => e.id === ep);
    const models = es?.models?.map(m => m.name) || [];
    const loaded = new Set(es?.loaded?.map(m => m.name) || []);
    const want = s.ai.ollama.model;
    if (want && !models.includes(want)) models.unshift(want);
    opts = models.map(m => [m, `${m}${loaded.has(m) ? " ● loaded" : ""}${m === want ? " (default)" : ""}`]);
    hint = es ? (es.online ? `${es.name} online · ${es.latency_ms} ms · ${es.models.length} models` : `${es.name} offline`) : "checking…";
  } else {
    opts = [[s.ai.openai.model, s.ai.openai.model || "(server default)"]];
    hint = s.ai.openai.url;
  }
  sel.innerHTML = opts.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join("");
  if (prev !== null && opts.some(o => o[0] === prev)) sel.value = prev;
  else if (prov === "ollama" && s.ai.ollama.model) sel.value = s.ai.ollama.model;
  $("#composerHint").textContent = hint;
}

// ---------------------------------------------------------------- status chips
async function refreshStatus(force = false) {
  try { st.status = await api(`/api/status${force ? "?force=1" : ""}`); } catch { return; }
  renderChips(); fillModels();
}

function renderChips() {
  const s = st.status, chips = [];
  if (s) {
    const c = s.claude;
    const cu = Session.usageBadge("claude");
    chips.push(`<button type="button" class="chip" data-chip="claude" title="${esc(cu?.title || c.path || "claude not found")}"><span class="dot ${cu?.cls === "pause" ? "pause" : c.connected ? (cu?.cls === "warn" ? "warn" : "ok") : "bad"}" aria-hidden="true"></span>Claude <b>${cu ? esc(cu.text) : c.connected ? esc(c.version || "ok") : (!c.installed ? "missing" : c.error ? "check failed" : "not logged in")}</b></button>`);
    for (const a of (s.agents || [])) {
      if (a.id === "claude" || !a.installed) continue;
      const au = Session.usageBadge(a.id);
      chips.push(`<button type="button" class="chip" data-chip="setup" title="${esc(au?.title || a.path || "")}"><span class="dot ${au?.cls === "pause" ? "pause" : a.logged_in === false || au?.cls === "warn" ? "warn" : "ok"}" aria-hidden="true"></span>${esc(a.name.replace(" CLI", ""))} <b>${au ? esc(au.text) : a.logged_in === false ? "sign in" : esc((a.version || "").split(" ").pop())}</b></button>`);
    }
    for (const n of (s.nodes || [])) {
      const g = n.info?.gen3d?.find(b => b.available);
      chips.push(`<button type="button" class="chip" data-chip="setup" title="${esc(n.active_url || n.url)} ${esc(n.error || "")}"><span class="dot ${n.online ? (n.paired ? "ok" : "warn") : "bad"}" aria-hidden="true"></span>${esc(n.name)} <b>${n.online ? (n.paired ? (g ? "3D ready" : "online") : "not paired") : "offline"}</b></button>`);
    }
    if (s.mlx?.enabled) chips.push(`<button type="button" class="chip" data-chip="ollama"><span class="dot ${s.mlx.online ? "ok" : "bad"}" aria-hidden="true"></span>MLX <b>${s.mlx.online ? "online" : "offline"}</b></button>`);
    for (const e of s.ollama) {
      const ld = e.loaded?.[0]?.name;
      chips.push(`<button type="button" class="chip" data-chip="ollama" title="${esc(e.active_url || e.url)} ${esc(e.error || "")}"><span class="dot ${e.online ? (ld ? "ok" : "warn") : "bad"}" aria-hidden="true"></span>${esc(e.name)} <b>${e.online ? (ld ? esc(ld) : `${e.latency_ms}ms idle`) : "offline"}</b></button>`);
    }
  }
  if (st.busy) chips.push(`<span class="chip busy-chip"><span class="dot" aria-hidden="true"></span><b>${document.body.classList.contains("busy-build") ? "building" : "AI working"}</b></span>`);
  else if (Session.session.paused?.reason === "limit") chips.push(`<span class="chip busy-chip"><span class="dot pause" aria-hidden="true"></span><b>paused · usage cap</b></span>`);
  $("#chips").innerHTML = chips.join("");
  $$("#chips [data-chip]").forEach(el => el.onclick = () => openSettings({ claude: "setup", setup: "setup", ollama: "ollama" }[el.dataset.chip] || "setup"));
}

// ---------------------------------------------------------------- websocket events
function connectWS() {
  const ws = new WebSocket(`ws://${location.host}/ws`);
  ws.onmessage = e => handle(JSON.parse(e.data));
  ws.onclose = () => setTimeout(connectWS, 1500);
}

function handle(ev) {
  if (ev.type === "settings") { st.settings = ev.settings; applySettings(); return; }
  if (ev.type === "pull") { window.dispatchEvent(new CustomEvent("hs-pull", { detail: ev })); return; }
  if (ev.project && ev.project !== st.cur) return;
  Refs.onEvent(ev);
  Session.onEvent(ev);
  switch (ev.type) {
    case "chat_system": case "chat_reload": case "paused":
      if (!st.live) api(`/api/projects/${st.cur}`).then(d => { st.chat = d.chat; st.meta = d.meta; renderChat(); });
      break;
    case "usage": refreshStatus(); break;
    case "chat_meta": { const L = liveBubble(); if (ev.model) L.el.querySelector(".who").textContent = `${ev.provider === "claude" ? "Claude" : ev.provider} · ${ev.model}`; break; }
    case "chat_delta": liveBubble().text += ev.text; scheduleLive(); break;
    case "chat_thinking": liveBubble().thinking += ev.text; scheduleLive(); break;
    case "chat_tool": liveBubble().tools.push(ev.text); scheduleLive(); break;
    case "chat_done": case "chat_error": {
      if (st.live) st.live.el.remove(); st.live = null;
      api(`/api/projects/${st.cur}`).then(d => { st.chat = d.chat; renderChat(); });
      if (ev.type === "chat_error") toast(ev.error, true);
      break;
    }
    case "job":
      if (ev.state === "start") { setBusy(ev.kind); break; }
      setBusy(null);
      if (ev.state === "interrupted" || ev.state === "paused") {     // no chat_done for these
        if (st.live) st.live.el.remove(); st.live = null;
        api(`/api/projects/${st.cur}`).then(d => { st.chat = d.chat; st.meta = d.meta; renderChat(); });
        if (ev.state === "paused") refreshStatus();
      }
      api(`/api/projects/${st.cur}`).then(d => { st.meta = d.meta; Tools.onBusyChange(); }).catch(() => {});
      break;
    case "phase": setPhase(ev.phase); break;
    case "build": {
      const bb = $("#buildbar");
      if (ev.state === "progress" || ev.state === "start") {
        bb.classList.remove("hidden");
        $("#bStage").textContent = `${ev.draft ? "Draft build" : "Building"} · ${ev.stage || "starting"}`;
        $("#bPct").textContent = ev.frac != null ? Math.round(ev.frac * 100) + "%" : "";
        $("#bFill").style.width = ((ev.frac || 0) * 100) + "%";
      } else { bb.classList.add("hidden"); if (ev.state === "error") toast("Build failed (see chat/log)", true); }
      break;
    }
    case "version":
      api(`/api/projects/${st.cur}`).then(async d => {
        st.versions = d.versions; renderVersions();
        const last = st.versions[st.versions.length - 1];
        if (last) await showVersion(last.version, true);
        toast(`v${last.version} ready`);
      });
      break;
  }
}

// ---------------------------------------------------------------- settings application
export function applySettings() {
  const pr = printer();
  if (pr) { viewer.setVolume(pr.volume); viewer.overhangAngle = pr.max_overhang || 45; }
  if (viewer.flags.overhang) viewer.toggle("overhang", true);
  fillProviders();
  fillInfo(st.versions.find(v => v.version === st.viewVer));
}
export async function reloadSettings() { st.settings = await api("/api/settings"); applySettings(); }
export { refreshStatus };

// ---------------------------------------------------------------- modals
// accessible modals: focus moves in, Esc closes, focus returns to the opener
const FOCUSABLE = 'button:not([disabled]), [href], input:not([type=hidden]):not(.hidden), select, textarea, [tabindex]:not([tabindex="-1"])';
export function openModal(el) {
  el = typeof el === "string" ? $(el) : el;
  el._opener = document.activeElement;
  el.classList.remove("hidden");
  setTimeout(() => { const f = [...el.querySelectorAll(FOCUSABLE)].find(x => x.offsetParent !== null && !x.classList.contains("x")); (f || el.querySelector(".x"))?.focus(); }, 30);
}
export function closeModal(el) {
  el = el.closest ? el.closest(".modal") || el : el;
  el.classList.add("hidden");
  el._opener?.focus?.();
}
const open = id => openModal(id);
const close = el => closeModal(el);
$$("[data-close]").forEach(b => b.onclick = () => close(b));
$$(".modal").forEach(m => m.addEventListener("mousedown", e => { if (e.target === m) closeModal(m); }));
addEventListener("keydown", e => {
  if (e.key !== "Escape") return;
  const m = [...document.querySelectorAll(".modal:not(.hidden)")].pop();
  if (m) { e.preventDefault(); closeModal(m); }
});
// keep Tab inside the open dialog
addEventListener("keydown", e => {
  if (e.key !== "Tab") return;
  const m = [...document.querySelectorAll(".modal:not(.hidden)")].pop(); if (!m) return;
  const f = [...m.querySelectorAll(FOCUSABLE)].filter(x => x.offsetParent !== null);
  if (!f.length) return;
  if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
  else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
});

function renderProjList() {
  $("#projList").innerHTML = st.projects.map(p => `
    <div class="projitem ${p.id === st.cur ? "cur" : ""}" data-id="${p.id}">
      <div class="t">${esc(p.title)}<small>${p.versions} versions · updated ${esc(p.updated || "")}</small></div>
      <button data-act="open">Open</button><button data-act="pkg">Export .holo</button><button data-act="del" class="danger">Delete</button>
    </div>`).join("") || `<div class="hint">No projects yet.</div>`;
  $$("#projList .projitem").forEach(el => {
    const id = el.dataset.id;
    el.querySelector('[data-act="open"]').onclick = () => { $("#mProjects").classList.add("hidden"); openProject(id); };
    el.querySelector('[data-act="pkg"]').onclick = () => { location.href = `/api/projects/${id}/package?all=${$("#pkgAll").checked ? 1 : 0}`; };
    el.querySelector('[data-act="del"]').onclick = async () => {
      if (!confirm(`Delete project "${st.projects.find(p => p.id === id)?.title}" permanently? Export a .holo first if you want a backup.`)) return;
      try { await api(`/api/projects/${id}`, { method: "DELETE" }); await loadProjects(); renderProjList();
        if (id === st.cur) openProject(st.projects[0]?.id); } catch (e) { toast(e.message, true); }
    };
  });
}

$("#btnProjects").onclick = async () => { await loadProjects(); renderProjList(); open("#mProjects"); };
let newStart = "idea", newImages = [];
function setNewStart(k) {
  newStart = k; $("#mNew").classList.toggle("start-image", k === "image");
  $$("#newTabs button").forEach(b => b.classList.toggle("active", b.dataset.start === k));
  $("#newGoal").placeholder = k === "image" ? "Optional: what should the 3D version be? (pose, use, size, what to keep or change)"
    : "Describe what you want; it will be sent to the AI as the first message.";
}
$$("#newTabs button").forEach(b => b.onclick = () => setNewStart(b.dataset.start));
function addNewImages(files) {
  newImages.push(...[...files].filter(f => f.type.startsWith("image/") || f.name.toLowerCase().endsWith(".svg")));
  $("#newThumbs").innerHTML = newImages.map(f => `<img src="${URL.createObjectURL(f)}" title="${esc(f.name)}">`).join("");
  if (newImages.length && !$("#newTitle").value) $("#newTitle").value = newImages[0].name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ");
  if (newImages.some(f => f.name.toLowerCase().endsWith(".svg"))) $("#newOutput").value = "relief";
}
$("#btnNewImg").onclick = () => $("#fileNewImg").click();
$("#fileNewImg").onchange = e => { addNewImages(e.target.files); e.target.value = ""; };
$("#newDrop").addEventListener("dragover", e => e.preventDefault());
$("#newDrop").addEventListener("drop", e => { e.preventDefault(); addNewImages(e.dataTransfer.files); });
$("#newOutput").onchange = () => { if ($("#newOutput").value === "relief" && ["trellis", "puffy", "sculpt"].includes($("#newMethod").value)) $("#newMethod").value = "relief"; };
$("#btnNew").onclick = () => { $("#mProjects").classList.add("hidden"); $("#newTitle").value = ""; $("#newGoal").value = ""; $("#newHeight").value = "";
  newImages = []; $("#newThumbs").innerHTML = ""; setNewStart("idea"); open("#mNew"); $("#newTitle").focus(); };
function resolveMethod(output, method) {
  if (method !== "auto") return method;
  if (output === "relief") return "relief";
  const genReady = (st.status?.nodes || []).some(n => n.online && n.paired && n.info?.gen3d?.some(b => b.available));
  return genReady ? "trellis" : "sculpt";
}
$("#btnCreate").onclick = async () => {
  const title = $("#newTitle").value.trim() || "Untitled";
  let goal = $("#newGoal").value.trim(); const h = parseFloat($("#newHeight").value);
  const fromImage = newStart === "image";
  if (fromImage && !newImages.length) return toast("Add at least one image", true);
  const output = $("#newOutput").value, method = resolveMethod(output, $("#newMethod").value);
  const body = { title, goal };
  if (fromImage) body.source = { output, method, relief_style: ["relief", "depth", "puffy"].includes(method) ? method : null, color_mode: $("#newColor").value };
  try {
    const p = await api("/api/projects", { method: "POST", body });
    if (h) await api(`/api/projects/${p.id}`, { method: "PATCH", body: { build: { height: h } } });
    if (fromImage) {
      await Refs.uploadRefs([newImages[0]], { role: "front", primary: true, slug: p.id });
      if (newImages.length > 1) await Refs.uploadRefs(newImages.slice(1), { role: "other", slug: p.id });
      if (["relief", "depth", "puffy"].includes(method)) {   // instant deterministic preview while planning
        await api(`/api/projects/${p.id}/template`, { method: "POST", body: { style: method === "relief" ? "layered" : method } });
        await api(`/api/projects/${p.id}/build`, { method: "POST", body: { draft: true, note: "preview from image (not approved yet)" } }).catch(() => {});
      }
      const label = { sculpt: "AI Sculpt", trellis: "TRELLIS.2 figurine", puffy: "puffy figurine", relief: "layered relief", depth: "depth relief" }[method];
      goal = `I've attached ${newImages.length} reference image(s) (primary: the front view). Make a ${output === "relief" ? "relief / badge" : "3D figurine"} from it using the ${label} method` +
        `${body.source.color_mode !== "single" ? `, colour mode: ${body.source.color_mode}` : ""}.` + (goal ? `\n\n${goal}` : "") +
        "\n\nStart by describing what you see in the reference (distinguishing features, palette, proportions), then ask your planning questions.";
    }
    $("#mNew").classList.add("hidden");
    await loadProjects(); await openProject(p.id);
    if (goal) { $("#input").value = goal; send(); }
  } catch (e) { toast(e.message, true); }
};
$("#btnImport").onclick = () => $("#fileImport").click();
$("#fileImport").onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  const fd = new FormData(); fd.append("file", f);
  try { const p = await (await fetch("/api/import", { method: "POST", body: fd })).json();
    if (!p.id) throw new Error(p.detail || "import failed");
    await loadProjects(); renderProjList(); toast(`Imported “${p.title}”`); }
  catch (err) { toast(err.message, true); }
  e.target.value = "";
};

// export dialog
$("#btnExport").onclick = () => {
  if (!st.versions.length) return toast("Build a version first", true);
  $("#exVer").value = st.viewVer; $("#exHeight").value = st.versions.find(v => v.version === st.viewVer)?.size_mm[2] || "";
  $("#exReport").innerHTML = ""; $("#exColor").value = st.meta?.source?.color_mode || "single"; renderExColor(); open("#mExport");
};
async function runCheck(thin) {
  $("#exReport").innerHTML = `<span>Checking…</span><span></span>`;
  try {
    const r = await api(`/api/projects/${st.cur}/check?version=${$("#exVer").value}${thin ? "&thin=1" : ""}`);
    const yes = (b, good = true) => `<b class="${b === good ? "ok-t" : "bad-t"}">${b ? "yes" : "no"}</b>`;
    $("#exReport").innerHTML = `
      <span>Size</span><span>${r.size_mm.join(" × ")} mm</span>
      <span>Fits ${esc(r.printer)}</span><span>${yes(r.fits)} (${r.volume_mm.join("×")})</span>
      <span>Watertight</span><span>${yes(r.watertight)}</span>
      <span>Overhang area</span><span>${r.overhang_pct}% ${r.needs_supports ? "· supports recommended (tree)" : "· likely support-free"}</span>
      <span>Bed contact</span><span>${r.base_area_mm2} mm²</span>
      <span>Material</span><span>${r.volume_cm3} cm³ solid</span>
      ${r.thin_pct != null ? `<span>Thin walls</span><span>${r.thin_pct}% of samples &lt; ${r.thin_threshold_mm} mm (min ${r.min_wall_mm} mm)</span>` : ""}`;
  } catch (e) { $("#exReport").innerHTML = `<span>Error</span><span class="bad-t">${esc(e.message)}</span>`; }
}
$("#btnCheck").onclick = () => runCheck(false);
$("#btnThin").onclick = () => runCheck(true);
async function renderExColor() {
  const mode = $("#exColor").value, box = $("#exColorBody");
  const slots = printer()?.materials || 1;
  $("#exFmt").disabled = mode === "parts";
  if (mode === "single") { box.innerHTML = "One solid, single-colour file. Paint guides (raised/recessed borders) come from the model itself."; return; }
  let rep; try { rep = await api(`/api/projects/${st.cur}/check?version=${$("#exVer").value}`); } catch (e) { box.textContent = e.message; return; }
  const hasParts = !!rep.parts;
  const buildBtn = `<button id="btnBuildParts">${hasParts ? "Rebuild" : "Build"} per-colour parts</button>`;
  if (mode === "layers") {
    box.innerHTML = rep.layer_swaps && rep.layer_swaps.swaps.length
      ? `Start with <b style="color:${rep.layer_swaps.start_color}">${rep.layer_swaps.start_color}</b>, layer ${rep.layer_swaps.layer_mm} mm:<br>` +
        rep.layer_swaps.swaps.map(s => `• at <b>Z = ${s.z_mm} mm</b> (after layer ${s.after_layer}) → <b style="color:${s.to_color}">${s.to_color}</b>`).join("<br>") +
        `<br>${esc(rep.layer_swaps.note)}<br>${buildBtn}`
      : `Swap heights come from the model's colour layers (best for reliefs). ${buildBtn}`;
  } else {
    box.innerHTML = (slots < 2 ? `<span class="bad-t">${esc(printer().name)} has 1 material slot</span>: per-colour parts are for multi-material printers or printing separately and gluing.<br>` : `${esc(printer().name)}: ${slots} material slots.<br>`) +
      (hasParts ? `${rep.parts.parts.length} parts: ` + rep.parts.parts.map(p => `<span style="color:${p.color}">■</span> ${esc(p.name)}`).join(", ") +
        `<br><button id="btnParts3mf" class="primary">Download 3MF (coloured objects)</button> <button id="btnPartsZip">ZIP of STLs</button> ` : "") + buildBtn;
    const a = $("#btnParts3mf"), z = $("#btnPartsZip");
    if (a) a.onclick = () => location.href = `/api/projects/${st.cur}/export?fmt=parts3mf&version=${$("#exVer").value}`;
    if (z) z.onclick = () => location.href = `/api/projects/${st.cur}/export?fmt=partszip&version=${$("#exVer").value}`;
  }
  const bp = $("#btnBuildParts");
  if (bp) bp.onclick = async () => {
    try { await api(`/api/projects/${st.cur}/parts/build`, { method: "POST" }); toast("Building parts… (progress top-right)");
      const wait = setInterval(async () => { if (!st.busy) { clearInterval(wait); renderExColor(); } }, 1500); }
    catch (e) { toast(e.message.includes("no build_materials") ? "This model has a single material (only image reliefs or models with build_materials() have colour parts)." : e.message, true); }
  };
}
$("#exColor").onchange = renderExColor;
$("#btnDoExport").onclick = () => {
  if ($("#exColor").value === "parts") return toast("Use the 3MF / ZIP buttons in the Colour section", true);
  const q = new URLSearchParams({ fmt: $("#exFmt").value, version: $("#exVer").value, mode: $("#exMode").value, height: $("#exHeight").value || 0 });
  location.href = `/api/projects/${st.cur}/export?${q}`;
};

// files dialog
$("#btnFiles").onclick = async () => {
  if (!st.cur) return;
  const files = await api(`/api/projects/${st.cur}/files`);
  $("#fileSel").innerHTML = Object.keys(files).map(f => `<option>${esc(f)}</option>`).join("");
  const show = () => $("#fileView").textContent = files[$("#fileSel").value] || "";
  $("#fileSel").onchange = show; show(); open("#mFiles");
};

// ---------------------------------------------------------------- wiring
$("#projSelect").onchange = e => openProject(e.target.value);
$("#verSelect").onchange = e => showVersion(e.target.value, true);
$("#cmpSelect").onchange = e => viewer.compare(e.target.value ? `/api/projects/${st.cur}/stl/${st.versions.find(v => v.version === +e.target.value).file}` : null);
$("#btnBuild").onclick = async () => { try { await api(`/api/projects/${st.cur}/build`, { method: "POST", body: { note: "manual rebuild" } }); } catch (e) { toast(e.message, true); } };
$("#btnStop").onclick = () => Session.interrupt();
Session.wire();
Tools.init(viewer);
st.onSessionRender = () => renderChips();
st.onUnitChange = () => { const v = st.versions.find(x => x.version === st.viewVer); if (v) fillInfo(v, viewer.mesh ? { size: viewer.size } : null); };
$("#btnSend").onclick = () => send();
$("#btnApprove").onclick = () => send({ approve: true });
$("#btnSettings").onclick = () => openSettings();
$("#btnChat").onclick = () => { const c = $("#main").classList.toggle("chat-collapsed"); $("#btnChat").setAttribute("aria-pressed", String(!c)); setTimeout(() => viewer.resize(), 50); };
$("#provSel").onchange = () => { localStorage.setItem("hs.provider", $("#provSel").value); fillModels(); };
$("#modelSel").onchange = () => localStorage.setItem("hs.model." + $("#provSel").value, $("#modelSel").value);
$("#input").addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } });
$("#msgs").addEventListener("click", e => { const v = e.target.closest("[data-ver]"); if (v) showVersion(v.dataset.ver, true); });
$$("[data-view]").forEach(b => b.onclick = () => viewer.setView(b.dataset.view));
$$("[data-tog]").forEach(b => { b.setAttribute("aria-pressed", String(b.classList.contains("on")));
  b.onclick = () => { b.classList.toggle("on"); b.setAttribute("aria-pressed", String(b.classList.contains("on"))); viewer.toggle(b.dataset.tog, b.classList.contains("on")); }; });

// image attachments: button, paste, drag-drop
function addImageFile(f) {
  if (!f.type.startsWith("image/")) return;
  const r = new FileReader(); r.onload = () => { st.images.push(r.result); renderThumbs(); }; r.readAsDataURL(f);
}
function renderThumbs() {
  $("#thumbs").innerHTML = st.images.map((s, i) => `<div class="th"><img src="${s}"><button data-i="${i}">✕</button></div>`).join("");
  $$("#thumbs button").forEach(b => b.onclick = () => { st.images.splice(+b.dataset.i, 1); renderThumbs(); });
}
$("#btnAttach").onclick = () => $("#fileAttach").click();
$("#fileAttach").onchange = e => { [...e.target.files].forEach(addImageFile); e.target.value = ""; };
$("#input").addEventListener("paste", e => [...(e.clipboardData?.files || [])].forEach(addImageFile));
$("#chat").addEventListener("dragover", e => e.preventDefault());
$("#chat").addEventListener("drop", e => { e.preventDefault(); [...e.dataTransfer.files].forEach(addImageFile); });

// keyboard (viewer)
addEventListener("keydown", e => {
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName) || document.querySelector(".modal:not(.hidden)")) return;
  const a = 0.08;
  if (e.key === "r" || e.key === "R") viewer.setView("iso");
  else if (e.key === "ArrowLeft") viewer.orbit(-a, 0); else if (e.key === "ArrowRight") viewer.orbit(a, 0);
  else if (e.key === "ArrowUp") viewer.orbit(0, -a); else if (e.key === "ArrowDown") viewer.orbit(0, a);
  else if (e.key === "+" || e.key === "=") viewer.zoom(0.87); else if (e.key === "-") viewer.zoom(1.15);
  else return;
  e.preventDefault();
});

// splitter
(() => {
  const sp = $("#splitter"); let drag = false;
  const w = localStorage.getItem("hs.chatw"); if (w) document.documentElement.style.setProperty("--chatw", w);
  const sync = () => sp.setAttribute("aria-valuenow", String(parseInt(getComputedStyle(document.documentElement).getPropertyValue("--chatw")) || 430));
  sync(); new MutationObserver(sync).observe(document.documentElement, { attributes: true, attributeFilter: ["style"] });
  sp.onmousedown = () => { drag = true; document.body.style.userSelect = "none"; };
  sp.addEventListener("keydown", e => {
    if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return;
    e.preventDefault();
    const cur = parseInt(getComputedStyle(document.documentElement).getPropertyValue("--chatw")) || 430;
    const px = Math.min(Math.max(cur + (e.key === "ArrowLeft" ? 30 : -30), 300), innerWidth * 0.6) + "px";
    document.documentElement.style.setProperty("--chatw", px); localStorage.setItem("hs.chatw", px); viewer.resize();
  });
  addEventListener("mouseup", () => { drag = false; document.body.style.userSelect = ""; });
  addEventListener("mousemove", e => {
    if (!drag) return;
    const px = Math.min(Math.max(innerWidth - e.clientX, 300), innerWidth * 0.6) + "px";
    document.documentElement.style.setProperty("--chatw", px); localStorage.setItem("hs.chatw", px);
  });
})();

// automation hooks used by tools/docs_screenshots.py and tests
Object.assign(window.holosmith, { openProject, showVersion, setPhase, handle, renderChat, openModal, closeModal });

// ---------------------------------------------------------------- boot
(async () => {
  await reloadSettings();
  try { st.demo = (await api("/api/health")).demo; } catch {}
  await loadProjects();
  connectWS();
  refreshStatus();
  setInterval(refreshStatus, 20000);
  const want = localStorage.getItem("hs.project");
  const id = st.projects.some(p => p.id === want) ? want : st.projects[0]?.id;
  if (id) await openProject(id);
  else { $("#empty").classList.remove("hidden"); $("#btnNew").click(); }
  if (location.hash === "#refs") Refs.showTab("refs");
  if (location.hash === "#setup" || (!st.settings.compute?.setup_done && location.hash !== "#refs"))
    setTimeout(() => openSettings("setup"), 400);
})();
