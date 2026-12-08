// Holosmith session status: busy light-up indicator, instant status card, usage-cap pause banner with
// countdown + auto-resume, interrupt/continue, queued messages and desktop notifications.
import { api, toast, state as st } from "/app.js";

const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const NAMES = { claude: "Claude", codex: "Codex", gemini: "Gemini", agy: "Antigravity", copilot: "Copilot",
  ollama: "Ollama", openai: "OpenAI-compatible", mlx: "MLX" };
const pname = p => NAMES[p] || p || "AI";
const PY_STEP = /hs\.py\s+(build|snap|compare|relief|parts)|\bbuild\b.*--draft/i;

const S = { kind: null, started: null, mode: "ai", last: "", stage: null, frac: null, paused: null, queue: [], timer: 0 };
export const session = S;

// ---------------------------------------------------------------- formatting
export function hms(sec) {
  sec = Math.max(0, Math.round(sec));
  const h = Math.floor(sec / 3600), m = Math.floor(sec % 3600 / 60), s = sec % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}` : `${m}:${String(s).padStart(2, "0")}`;
}
const clock = ts => new Date(ts * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });

// ---------------------------------------------------------------- notifications
let asked = false;
export function askNotify() {                 // called from a user gesture (Send)
  if (asked || !("Notification" in window) || Notification.permission !== "default") return;
  asked = true; Notification.requestPermission().catch(() => {});
}
function notify(title, body) {
  try { if ("Notification" in window && Notification.permission === "granted" && document.hidden) new Notification(title, { body, icon: "/brand/icon.svg" }); } catch {}
}

// ---------------------------------------------------------------- project open / events
export function setProject(d) {
  S.kind = d.busy || null;
  S.started = d.activity?.started || (d.busy ? Date.now() / 1000 : null);
  S.last = d.activity?.tools?.slice(-1)[0]?.text || "";
  S.mode = d.busy === "build" || PY_STEP.test(S.last) ? "build" : "ai";
  S.stage = d.activity?.stage || null; S.frac = d.activity?.frac ?? null;
  S.paused = d.meta?.paused || null; S.queue = d.meta?.queue || [];
  render();
}

export function onEvent(ev) {
  switch (ev.type) {
    case "job":
      if (ev.state === "start") { S.kind = ev.kind; S.started = ev.started || Date.now() / 1000; S.last = ""; S.mode = ev.kind === "build" ? "build" : "ai"; S.stage = null; }
      else {
        const was = S.kind; S.kind = null; S.stage = null;
        if (ev.state === "done" && was === "chat") notify("Holosmith: AI finished", st.meta?.title || "");
        if (ev.state === "error") notify("Holosmith: step failed", ev.error?.slice(0, 120) || "");
      }
      break;
    case "chat_tool": S.last = ev.text; S.mode = PY_STEP.test(ev.text) ? "build" : "ai"; break;
    case "chat_delta": if (S.kind === "chat" && S.mode !== "ai" && !S.stage) S.mode = "ai"; break;
    case "build":
      if (ev.state === "start" || ev.state === "progress") { S.mode = "build"; S.stage = ev.stage || "starting"; S.frac = ev.frac ?? null; }
      else { S.stage = null; S.frac = null; if (S.kind === "chat") S.mode = "ai"; }
      break;
    case "paused":
      S.paused = ev.paused;
      if (ev.paused?.reason === "limit") notify(`Holosmith: ${pname(ev.paused.provider)} usage limit reached`,
        ev.paused.auto ? `Paused. Resumes automatically at about ${clock(ev.paused.resumes_at)}.` : "Paused until the window resets.");
      break;
    case "resumed": notify("Holosmith: resuming", `${pname(ev.provider)} usage window reopened; continuing your design.`);
      toast(`${pname(ev.provider)} is available again: resuming`); break;
    case "queue": S.queue = ev.queue || []; break;
    case "usage":
      if (ev.kind === "warning") toast(`${pname(ev.provider)}: ${Math.round(ev.utilization ?? 0) || "most"}${ev.utilization != null ? "%" : ""} of the ${ev.window || "usage"} window used${ev.resets_at ? `; resets ${clock(ev.resets_at)}` : ""}.`);
      break;
    default: return;
  }
  render();
}

// ---------------------------------------------------------------- render
export function render() {
  const busy = !!S.kind, limit = S.paused?.reason === "limit", user = S.paused?.reason === "user";
  const b = document.body.classList;
  b.toggle("busy-ai", busy && S.mode === "ai");
  b.toggle("busy-build", busy && S.mode === "build");
  b.toggle("paused-limit", !busy && limit);
  // title prefix
  const base = st.baseTitle || document.title.replace(/^(● |⏸ )/, "");
  st.baseTitle = base;
  document.title = (busy ? "● " : limit ? "⏸ " : "") + base;
  // strip
  $("#busyStrip").classList.toggle("hidden", !busy);
  if (busy) {
    const label = S.mode === "build"
      ? (S.kind === "build" ? (S.stage === "resizing" || S.stage === "scaling mesh" ? "Resizing" : "Building / rendering") : "AI is building / rendering")
      : "AI thinking";
    $("#bsLabel").textContent = label + (S.stage ? ` · ${S.stage}${S.frac != null ? " " + Math.round(S.frac * 100) + "%" : ""}` : "");
    $("#bsLast").textContent = S.last ? S.last : "";
    $("#bsLast").title = S.last;
  }
  // continue / interrupt
  $("#btnContinue").classList.toggle("hidden", busy || !user);
  // pause banner
  const pb = $("#pauseBanner");
  pb.classList.toggle("hidden", busy || !limit);
  if (limit) {
    const p = S.paused, prov = pname(p.provider);
    $("#pbTitle").textContent = `⏸ ${prov} usage limit reached`;
    $("#pbText").textContent = `${p.window ? `(${p.window} window) ` : ""}Your work so far is saved. ` +
      (p.auto ? (p.reset_known ? `Holosmith resumes automatically at about ${clock(p.resumes_at)}.`
                               : `Reset time not reported: checking again at ${clock(p.resumes_at)} (every 20 min).`)
              : "Press Resume when the window has reset.") + " Or switch AI provider below and keep going.";
    $("#btnCancelResume").classList.toggle("hidden", !p.auto);
  }
  renderQueue();
  tick();
  clearInterval(S.timer);
  if (busy || limit) S.timer = setInterval(tick, 1000);
  st.onSessionRender?.();
}

function tick() {
  if (S.kind && S.started) $("#bsTime").textContent = hms(Date.now() / 1000 - S.started);
  if (S.paused?.reason === "limit" && S.paused.resumes_at) {
    const left = S.paused.resumes_at - Date.now() / 1000;
    $("#pbCount").textContent = !S.paused.auto ? "" : left > 0 ? `Resumes in ${hms(left)}` : "Resuming…";
  }
}

function renderQueue() {
  const box = $("#queueBox");
  box.classList.toggle("hidden", !S.queue.length);
  box.innerHTML = S.queue.map(q => `<div class="q"><span>🕓 <b>Queued:</b> ${esc(q.text)}</span>
    <button type="button" data-unq="${esc(q.id)}" aria-label="Remove this queued message">✕</button></div>`).join("") +
    (S.queue.length ? `<div class="hint">${S.kind ? "Sent to the AI as soon as the current step finishes." : S.paused?.reason === "limit" ? "Sent along when the AI resumes." : "Sent with your next message."}</div>` : "");
  box.querySelectorAll("[data-unq]").forEach(b => b.onclick = () => api(`/api/projects/${st.cur}/queue/${b.dataset.unq}`, { method: "DELETE" }).catch(e => toast(e.message, true)));
}

// ---------------------------------------------------------------- instant status (no AI)
export async function statusCard() {
  let d; try { d = await api(`/api/projects/${st.cur}/activity`); } catch (e) { return toast(e.message, true); }
  const a = d.activity, p = d.paused, lv = d.last_version || {};
  const lines = [];
  if (a) {
    lines.push(`<b>${a.kind === "chat" ? `${esc(pname(a.provider))}${a.model ? " · " + esc(a.model) : ""} is working` : "Building"}</b> for ${hms(a.elapsed)}${a.cancelled ? " (interrupting…)" : ""}.`);
    if (a.stage) lines.push(`Build stage: ${esc(a.stage)}${a.frac != null ? ` (${Math.round(a.frac * 100)}%)` : ""}.`);
    if (a.tools?.length) lines.push(`Recent steps:<ul>${a.tools.slice(-5).map(t => `<li>${esc(t.text)} <small>(${hms(Date.now() / 1000 - t.t)} ago)</small></li>`).join("")}</ul>`);
    else if (a.kind === "chat") lines.push("The AI is thinking (no tool steps yet).");
  } else if (p?.reason === "limit") {
    lines.push(`<b>Paused:</b> ${esc(pname(p.provider))} usage limit${p.window ? ` (${esc(p.window)} window)` : ""}. ${p.auto ? `Auto-resume at about ${esc(p.resumes_label || clock(p.resumes_at))}.` : "Auto-resume is off."}`);
  } else if (p?.reason === "user") lines.push("<b>Interrupted.</b> Press Continue or send a new instruction.");
  else lines.push("<b>Idle.</b> Nothing is running.");
  lines.push(`Phase: ${esc(d.phase)} · ${d.versions} version(s)${lv.version ? ` · latest v${lv.version} (${(lv.size_mm || []).join(" × ")} mm, ${esc(lv.built || "")})` : ""}.`);
  const capped = Object.entries(d.usage || {}).filter(([, u]) => u.blocked).map(([k, u]) => `${pname(k)} capped until ${u.resets_label || "?"}`);
  if (capped.length) lines.push(esc(capped.join(" · ")) + ".");
  if (d.queue?.length) lines.push(`${d.queue.length} message(s) queued for the AI.`);
  const div = document.createElement("div");
  div.className = "msg statuscard"; div.setAttribute("role", "status");
  div.innerHTML = `<div class="meta"><span>Status · ${new Date().toLocaleTimeString()}</span><span>(from Holosmith, not the AI)</span></div>` + lines.map(l => `<div>${l}</div>`).join("");
  const box = $("#msgs"); box.appendChild(div); box.scrollTop = box.scrollHeight;
}

// ---------------------------------------------------------------- usage badge for status chips
export function usageBadge(pid) {
  const u = st.status?.usage?.[pid];
  if (!u) return null;
  if (u.blocked) return { cls: "pause", text: `capped${u.resets_label ? " · " + u.resets_label : ""}`, title: u.message || "" };
  if (u.utilization != null && u.utilization >= 50)
    return { cls: u.utilization >= 80 ? "warn" : "ok", text: `${Math.round(u.utilization)}%`, title: `${Math.round(u.utilization)}% of the ${u.window || "usage"} window used${u.resets_label ? "; resets " + u.resets_label : ""}` };
  return null;
}

// ---------------------------------------------------------------- wiring
export function wire() {
  $("#btnStatus").onclick = statusCard;
  $("#btnContinue").onclick = () => api(`/api/projects/${st.cur}/resume`, { method: "POST" }).catch(e => toast(e.message, true));
  $("#btnResumeNow").onclick = () => api(`/api/projects/${st.cur}/resume`, { method: "POST" }).catch(e => toast(e.message, true));
  $("#btnCancelResume").onclick = () => api(`/api/projects/${st.cur}/paused`, { method: "DELETE" }).catch(e => toast(e.message, true));
  addEventListener("keydown", e => {                       // Esc interrupts, like the Claude CLI
    if (e.key !== "Escape" || !S.kind || document.querySelector(".modal:not(.hidden)")) return;
    if (document.activeElement?.closest?.("#paintPanel")) return;
    e.preventDefault(); interrupt();
  });
}

export function interrupt() {
  if (!S.kind) return;
  api(`/api/projects/${st.cur}/interrupt`, { method: "POST" }).then(() => toast("Interrupting… the AI session is kept")).catch(e => toast(e.message, true));
}
