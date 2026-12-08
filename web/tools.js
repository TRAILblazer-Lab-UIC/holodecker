// Holosmith viewer tools: paint colours (whole model + per-colour parts), rulers (mm/in) and
// quick proportional resize without the AI.
import { api, toast, state as st, printer } from "/app.js";

const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const BASIC = [["White", "#f4f4f0"], ["Black", "#1c1c1e"], ["Grey", "#8e9096"], ["Red", "#d7263d"], ["Orange", "#f08a24"],
  ["Yellow", "#ffd23f"], ["Green", "#3bb273"], ["Blue", "#2d6ed8"], ["Purple", "#7b4bc4"], ["Pink", "#f27eb4"]];
const IN = 25.4;
let viewer, parts = null, partsVer = null, sel = -1;      // sel: -1 = whole model, i = part i
const T = { unit: localStorage.getItem("hs.unit") || "mm", base: null, k: 1 };
export const tools = T;

// ---------------------------------------------------------------- units
const toU = mm => T.unit === "in" ? mm / IN : mm;
const fromU = v => T.unit === "in" ? v * IN : v;
const fmt = mm => T.unit === "in" ? toU(mm).toFixed(2) : toU(mm).toFixed(1);
export const fmtSize = arr => arr.map(fmt).join(" × ") + (T.unit === "in" ? " in" : " mm");

function setUnit(u) {
  T.unit = u; localStorage.setItem("hs.unit", u);
  const b = $("#btnUnit"); b.textContent = u;
  b.setAttribute("aria-label", u === "mm" ? "Units: millimetres (click for inches)" : "Units: inches (click for millimetres)");
  viewer.setRulers(viewer.flags.rulers, u);
  $("#szUnit").textContent = u;
  for (const id of ["szW", "szD", "szH"]) $("#" + id).step = u === "in" ? "0.01" : "0.1";
  fillSize(false);
  st.onUnitChange?.();
}

// ---------------------------------------------------------------- paint
const paintKey = () => `hs.paint.${st.cur}`;
function currentHex() { return sel < 0 ? (localStorage.getItem(paintKey()) || "#f0a860") : parts[sel].color; }

function renderPaint() {
  $("#paintTarget").textContent = sel < 0 ? "Whole model" : `Part: ${parts[sel].name}`;
  const hex = currentHex().toLowerCase();
  $("#swatches").innerHTML = BASIC.map(([n, c]) => `<button type="button" style="background:${c}" data-c="${c}" title="${n}" aria-label="${n}" aria-pressed="${c === hex}"></button>`).join("");
  $("#swatches").querySelectorAll("[data-c]").forEach(b => b.onclick = () => pick(b.dataset.c));
  $("#paintWheel").value = hex; $("#paintHex").textContent = hex;
  const list = $("#partList");
  if (parts?.length) {
    list.innerHTML = `<div class="hint" style="margin-top:6px">Per-colour parts (v${partsVer}): pick one, then a colour</div>` +
      `<div class="partrow"><button type="button" class="sw" style="background:${esc(localStorage.getItem(paintKey()) || "#f0a860")}" data-sel="-1" aria-pressed="${sel < 0}" aria-label="Whole model"></button><span>Whole model (one colour)</span></div>` +
      parts.map((p, i) => `<div class="partrow"><button type="button" class="sw" style="background:${esc(p.color)}" data-sel="${i}" aria-pressed="${sel === i}" aria-label="Select part ${esc(p.name)}"></button>
        <span title="${esc(p.name)}">${esc(p.name)}</span>${p.color !== p.model_color ? `<button type="button" data-reset="${i}" title="Back to the model's colour ${esc(p.model_color)}">↺</button>` : ""}</div>`).join("");
    list.querySelectorAll("[data-sel]").forEach(b => b.onclick = () => { sel = +b.dataset.sel; showPartsMode(); renderPaint(); });
    list.querySelectorAll("[data-reset]").forEach(b => b.onclick = () => { sel = +b.dataset.reset; pick(parts[sel].model_color); });
    $("#partHint").textContent = "Part colours are also used by the 3MF colour export.";
  } else {
    list.innerHTML = "";
    $("#partHint").textContent = st.versions.length ? "Models with several materials can show each colour part: Export › Colour › Build per-colour parts." : "";
  }
}

function showPartsMode() {          // whole-model colour vs parts preview
  st.paintParts = sel >= 0;
  if (sel >= 0 && parts && !viewer.parts) viewer.loadParts(parts);
  if (sel < 0 && viewer.parts) viewer.clearParts();
}

let saveT = 0;
function pick(hex) {
  hex = hex.toLowerCase();
  if (!viewer.flags.paint) { const b = document.querySelector('[data-tog="paint"]'); b?.click(); }
  if (sel < 0) { localStorage.setItem(paintKey(), hex); viewer.setPaint(hex); }
  else {
    parts[sel].color = hex; viewer.setPartColor(sel, hex);
    clearTimeout(saveT);
    saveT = setTimeout(() => api(`/api/projects/${st.cur}/part_colors`, { method: "PUT",
      body: { colors: Object.fromEntries(parts.filter(p => p.color !== p.model_color).map(p => [p.name, p.color])) } }).catch(e => toast(e.message, true)), 400);
  }
  renderPaint();
}

async function loadPartsFor(ver) {
  parts = null; partsVer = null; sel = -1; st.paintParts = false; viewer.clearParts();
  try {
    const d = await api(`/api/projects/${st.cur}/parts?version=${ver}`);
    if (d.parts?.length) { parts = d.parts; partsVer = d.version; }
  } catch {}
  if (parts) {                      // multi-colour model: Paint shows each part in its colour
    sel = 0; st.paintParts = true; await viewer.loadParts(parts);
  }
  if (!$("#paintPanel").classList.contains("hidden")) renderPaint();
}

function openPaint(open) {
  const p = $("#paintPanel");
  p.classList.toggle("hidden", !open);
  $("#btnPaintPick").setAttribute("aria-expanded", String(open));
  if (open) { renderPaint(); p.querySelector("button[data-c]")?.focus(); }
}

// ---------------------------------------------------------------- quick resize
function fillSize(reset = true) {
  const v = st.versions.find(x => x.version === st.viewVer);
  $("#sizeEdit").classList.toggle("hidden", !v);
  if (!v) return;
  if (reset || !T.base) { T.base = viewer.mesh ? [viewer.size.x, viewer.size.y, viewer.size.z] : v.size_mm.slice(); T.k = 1; }
  const cur = T.base.map(x => x * T.k);
  ["szW", "szD", "szH"].forEach((id, i) => { if (document.activeElement !== $("#" + id)) $("#" + id).value = fmt(cur[i]); });
  sizeHint();
}

function sizeHint() {
  const cur = T.base.map(x => x * T.k), pr = printer();
  const changed = Math.abs(T.k - 1) > 1e-4;
  $("#btnSzApply").disabled = !changed || !!st.busy;
  const fits = pr ? cur.every((x, i) => x <= pr.volume[i] * 0.95 + 1e-6) : true;
  $("#szHint").innerHTML = changed
    ? `×${T.k.toFixed(3)} → ${esc(fmtSize(cur))}. ${fits ? '<span class="ok-t">Fits the printer.</span>' : `<span class="bad-t">Larger than ${esc(pr.name)} can print (95% of its volume); a full rebuild would shrink it to fit.</span>`}`
    : "Type one size; the others follow.";
  const locked = st.meta?.build?.height_locked;
  const showFull = (changed && T.k > 1.5) || locked || st.versions.find(x => x.version === st.viewVer)?.resized_from;
  $("#szFullRow").classList.toggle("hidden", !showFull);
  $("#szLock").innerHTML = locked
    ? `Height locked at ${esc(fmt(st.meta.build.height))} ${T.unit} for future builds. <button type="button" id="btnUnlock" style="padding:0 6px;font-size:11.5px">Unlock</button>`
    : (changed && T.k > 1.5 ? "Large scale-up: re-mesh for finer detail." : "Re-mesh this size from the model code.");
  $("#btnUnlock")?.addEventListener("click", async () => {
    try { st.meta = await api(`/api/projects/${st.cur}/unlock_height`, { method: "POST" }); sizeHint(); toast("Height unlocked: the model or printer default decides again"); }
    catch (e) { toast(e.message, true); }
  });
  $("#btnSzFull").disabled = !!st.busy;
}

function onSizeInput(i) {
  const raw = parseFloat($(["#szW", "#szD", "#szH"][i]).value);
  if (!(raw > 0) || !T.base) return;
  T.k = fromU(raw) / T.base[i];
  const cur = T.base.map(x => x * T.k);
  ["szW", "szD", "szH"].forEach((id, j) => { if (j !== i) $("#" + id).value = fmt(cur[j]); });
  sizeHint();
}

async function applySize() {
  if (Math.abs(T.k - 1) < 1e-4) return;
  try {
    await api(`/api/projects/${st.cur}/resize`, { method: "POST", body: { k: T.k, version: st.viewVer } });
    toast(`Resizing ×${T.k.toFixed(3)}… (new version, no AI)`);
  } catch (e) { toast(e.message, true); }
}

async function rebuildFull() {
  const h = T.base[2] * T.k;
  try {
    const build = { ...(st.meta.build || {}), height: +h.toFixed(2), height_locked: true };
    st.meta = await api(`/api/projects/${st.cur}`, { method: "PATCH", body: { build } });
    await api(`/api/projects/${st.cur}/build`, { method: "POST", body: { note: `full detail at H ${h.toFixed(1)} mm` } });
    toast("Re-meshing at full detail… (progress top-right)");
  } catch (e) { toast(e.message, true); }
}

// ---------------------------------------------------------------- hooks from app.js
export function onVersionShown(v) {
  fillSize(true);
  if (v && v.version !== partsVer) loadPartsFor(v.version);
  const hex = localStorage.getItem(paintKey()); if (hex) viewer.setPaint(hex);
}
export function onBusyChange() { if (T.base) sizeHint(); }
export function onProjectOpen() { parts = null; partsVer = null; sel = -1; viewer.clearParts(); openPaint(false); }

export function init(v) {
  viewer = v;
  $("#btnPaintPick").onclick = () => openPaint($("#paintPanel").classList.contains("hidden"));
  $("#btnPaintClose").onclick = () => { openPaint(false); $("#btnPaintPick").focus(); };
  $("#paintPanel").addEventListener("keydown", e => { if (e.key === "Escape") { e.stopPropagation(); openPaint(false); $("#btnPaintPick").focus(); } });
  $("#paintWheel").addEventListener("input", e => pick(e.target.value));
  // rulers: default off
  const rb = $("#btnRulers"), on = localStorage.getItem("hs.rulers") === "1";
  const setR = o => { rb.classList.toggle("on", o); rb.setAttribute("aria-pressed", String(o)); viewer.setRulers(o, T.unit); localStorage.setItem("hs.rulers", o ? "1" : "0"); };
  rb.onclick = () => setR(!rb.classList.contains("on"));
  setR(on);
  $("#btnUnit").onclick = () => setUnit(T.unit === "mm" ? "in" : "mm");
  setUnit(T.unit);
  ["szW", "szD", "szH"].forEach((id, i) => {
    $("#" + id).addEventListener("input", () => onSizeInput(i));
    $("#" + id).addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); applySize(); } if (e.key === "Escape") { e.stopPropagation(); fillSize(true); } });
    $("#" + id).addEventListener("blur", () => fillSize(false));
  });
  $("#btnSzApply").onclick = applySize;
  $("#btnSzFull").onclick = rebuildFull;
}
