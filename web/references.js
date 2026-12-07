// References (any project), vision analysis, reference overlay, likeness compare, PARAMS sliders.
import { api, state, toast, providerOptions, mdRender } from "/app.js";

const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const R = { refs: [], roles: [], ops: {}, analysis: "" };
const refUrl = f => `/api/projects/${state.cur}/reference/${encodeURIComponent(f)}?t=${Date.now()}`;

// ---------------------------------------------------------------- chat / references tabs
export function showTab(which) {
  const refs = which === "refs";
  $("#tabChat").classList.toggle("on", !refs); $("#tabRefs").classList.toggle("on", refs);
  $("#msgs").classList.toggle("hidden", refs); $("#composer").classList.toggle("hidden", refs);
  $("#refsPane").classList.toggle("hidden", !refs);
  if (refs) renderRefs();
}
$("#tabChat").onclick = () => showTab("chat");
$("#tabRefs").onclick = () => showTab("refs");

// ---------------------------------------------------------------- load / render
export async function loadRefs() {
  if (!state.cur) return;
  const d = await api(`/api/projects/${state.cur}/references`);
  Object.assign(R, { refs: d.refs, roles: d.roles, ops: d.clean_ops, analysis: d.analysis });
  document.body.classList.toggle("has-refs", R.refs.length > 0);
  $("#refCount").textContent = R.refs.length ? `(${R.refs.length})` : "";
  const prim = R.refs.find(r => r.primary);
  $("#refOverlay").src = prim ? refUrl(prim.file) : "";
  if (!$("#refsPane").classList.contains("hidden")) renderRefs();
}

function renderRefs() {
  $("#refGrid").innerHTML = R.refs.map(r => `
    <div class="refcard ${r.primary ? "primary" : ""}" data-f="${esc(r.file)}">
      <img src="${refUrl(r.file)}" alt="Reference ${esc(r.file)} (${esc(r.role)})" loading="lazy">
      <div class="rb">
        <div class="row">${r.primary ? '<span class="tagp" title="Primary: drives templates and likeness checks">★ primary</span>' : `<button type="button" data-a="primary" title="Make primary">☆ make primary</button>`}
          <span class="spacer" style="flex:1"></span><button type="button" data-a="del" class="danger" title="Remove" aria-label="Remove ${esc(r.file)}">✕</button></div>
        <select data-a="role" aria-label="Role of ${esc(r.file)}">${R.roles.map(x => `<option ${x === r.role ? "selected" : ""}>${x}</option>`).join("")}</select>
        <input data-a="note" value="${esc(r.note)}" aria-label="Note for ${esc(r.file)}" placeholder="note (what to take from it)">
        <div class="row"><select data-a="op" aria-label="Clean up ${esc(r.file)}"><option value="">Clean up…</option>
          <option value="remove_bg,crop">Remove background + crop</option><option value="simplify">Flatten colours</option>
          <option value="remove_bg,crop,simplify">BG + crop + flatten</option><option value="contrast">Contrast (photo)</option>
          <option value="remove_bg,crop,square">Square for 3D generator</option></select></div>
        ${r.cleaned_from ? `<span class="hint">from ${esc(r.cleaned_from)}</span>` : ""}
      </div></div>`).join("") || `<div class="hint">No references yet.</div>`;
  $$("#refGrid .refcard").forEach(card => {
    const f = card.dataset.f;
    const patch = body => api(`/api/projects/${state.cur}/references/${encodeURIComponent(f)}`, { method: "PATCH", body }).then(loadRefs);
    card.querySelector('[data-a="role"]').onchange = e => patch({ role: e.target.value });
    card.querySelector('[data-a="note"]').onchange = e => patch({ note: e.target.value });
    const pb = card.querySelector('[data-a="primary"]'); if (pb) pb.onclick = () => patch({ primary: true });
    card.querySelector('[data-a="del"]').onclick = async () => {
      if (!confirm(`Remove reference ${f}? The file is deleted from this project.`)) return;
      await api(`/api/projects/${state.cur}/references/${encodeURIComponent(f)}`, { method: "DELETE" }); loadRefs();
    };
    card.querySelector('[data-a="op"]').onchange = async e => {
      const ops = e.target.value.split(",").filter(Boolean); if (!ops.length) return;
      let colors = 0;
      if (ops.includes("simplify")) colors = parseInt(prompt("How many colours? (0 = auto)", "0") || "0") || 0;
      toast("Cleaning…");
      try { const r = await api(`/api/projects/${state.cur}/references/${encodeURIComponent(f)}/clean`, { method: "POST", body: { ops, colors, primary: card.classList.contains("primary") } });
        toast(`Created ${r.cleaned.file}`); loadRefs(); } catch (err) { toast(err.message, true); }
    };
  });
  const rounds = (R.analysis.match(/^## Analysis round/gm) || []).length;
  $("#anaRounds").textContent = rounds ? `${rounds} round(s) so far` : "";
  $("#btnAnalyze").textContent = rounds ? `Run analysis round ${rounds + 1}` : "Analyse references";
  $("#anaText").classList.toggle("hidden", !R.analysis);
  $("#anaText").innerHTML = R.analysis ? mdRender(R.analysis) : "";
  $("#anaProv").innerHTML = providerOptions({ visionHint: true });
}

// ---------------------------------------------------------------- upload
export async function uploadRefs(files, { role = "other", primary = false, slug = state.cur } = {}) {
  const fd = new FormData();
  [...files].forEach(f => fd.append("files", f));
  const q = new URLSearchParams({ role, primary });
  const r = await fetch(`/api/projects/${slug}/references?${q}`, { method: "POST", body: fd });
  const d = await r.json(); if (!r.ok) throw new Error(d.detail || "upload failed");
  return d;
}
$("#btnRefAdd").onclick = () => $("#fileRef").click();
$("#fileRef").onchange = async e => {
  try { await uploadRefs(e.target.files, { role: R.refs.length ? "other" : "front", primary: !R.refs.length }); loadRefs(); }
  catch (err) { toast(err.message, true); }
  e.target.value = "";
};
const drop = $("#refDrop");
drop.addEventListener("dragover", e => { e.preventDefault(); drop.classList.add("over"); });
drop.addEventListener("dragleave", () => drop.classList.remove("over"));
drop.addEventListener("drop", async e => {
  e.preventDefault(); drop.classList.remove("over");
  try { await uploadRefs(e.dataTransfer.files, { role: R.refs.length ? "other" : "front", primary: !R.refs.length }); loadRefs(); }
  catch (err) { toast(err.message, true); }
});

// ---------------------------------------------------------------- analysis
$("#btnAnalyze").onclick = async () => {
  if (!R.refs.length) return toast("Add reference images first", true);
  const [provider, endpoint] = $("#anaProv").value.split("|");
  const model = provider === "ollama" && endpoint ? `${endpoint}|` : null;
  try {
    await api(`/api/projects/${state.cur}/references/analyze`, { method: "POST", body: { provider, model, guidance: $("#anaGuide").value } });
    $("#anaGuide").value = ""; toast("Analysing… (streams into the chat)"); showTab("chat");
  } catch (e) { toast(e.message, true); }
};

// ---------------------------------------------------------------- overlay + likeness
$("#btnRefOv").onclick = () => { $("#btnRefOv").classList.toggle("on"); $("#refOverlay").classList.toggle("hidden", !$("#btnRefOv").classList.contains("on")); };
$("#refOpacity").oninput = e => $("#refOverlay").style.opacity = e.target.value / 100;
$("#btnCompare").onclick = async () => {
  if (!state.versions.length) return toast("Build a version first", true);
  toast("Comparing with the reference…");
  try {
    const r = await api(`/api/projects/${state.cur}/compare`, { method: "POST", body: { version: state.viewVer } });
    showImageModal(`Likeness v${r.version}: silhouette IoU ${r.iou.toFixed(2)} · missing ${(r.missing * 100).toFixed(0)}% · extra ${(r.extra * 100).toFixed(0)}%`,
      `/api/projects/${state.cur}/file/out/compare/v${String(r.version).padStart(2, "0")}.png?t=${Date.now()}`);
  } catch (e) { toast(e.message, true); }
};
function showImageModal(title, src) {
  let m = $("#mImage");
  if (!m) {
    m = document.createElement("div"); m.id = "mImage"; m.className = "modal";
    m.innerHTML = `<div class="dialog imgmodal" role="dialog" aria-modal="true" aria-labelledby="mImageH"><h2 id="mImageH"><span class="t"></span><button class="x" aria-label="Close dialog">✕</button></h2><div class="body"><img alt="Reference, silhouette overlay and model render side by side"></div></div>`;
    document.body.appendChild(m);
    m.querySelector(".x").onclick = () => m.classList.add("hidden");
    m.addEventListener("mousedown", e => { if (e.target === m) m.classList.add("hidden"); });
  }
  m.querySelector(".t").textContent = title; m.querySelector("img").src = src; m.classList.remove("hidden");
}

// ---------------------------------------------------------------- PARAMS sliders
let pTimer = 0;
export async function loadParams() {
  if (!state.cur) return;
  let d; try { d = await api(`/api/projects/${state.cur}/params`); } catch { return; }
  const spec = d.spec || {}, keys = Object.keys(spec);
  $("#btnParams").classList.toggle("hidden", !keys.length);
  if (!keys.length) { $("#paramsPanel").classList.add("hidden"); return; }
  $("#paramsBody").innerHTML = keys.map(k => { const p = spec[k];
    return `<div class="prm"><div class="l"><label for="prm_${k}">${esc(k.replace(/_/g, " "))}</label><b id="pv_${k}" aria-hidden="true">${p.value}</b></div>
      <input type="range" id="prm_${k}" data-k="${k}" min="${p.min}" max="${p.max}" step="${p.step ?? "any"}" value="${p.value}"></div>`; }).join("");
  $$("#paramsBody input").forEach(inp => inp.oninput = () => {
    $(`#pv_${inp.dataset.k}`).textContent = inp.value;
    clearTimeout(pTimer); pTimer = setTimeout(saveParams, 700);
  });
  $("#btnParamsReset").onclick = () => { $$("#paramsBody input").forEach(i => { i.value = spec[i.dataset.k].default; $(`#pv_${i.dataset.k}`).textContent = i.value; }); saveParams(); };
}
async function saveParams() {
  const values = {}; $$("#paramsBody input").forEach(i => values[i.dataset.k] = parseFloat(i.value));
  try { await api(`/api/projects/${state.cur}/params`, { method: "PUT", body: { values } }); }
  catch (e) { toast(e.message, true); }
}
$("#btnParams").onclick = () => { $("#btnParams").classList.toggle("on"); $("#paramsPanel").classList.toggle("hidden"); };

export function onProjectOpen() { loadRefs(); loadParams(); }
export function onEvent(ev) {
  if (ev.type === "references") loadRefs();
  if (ev.type === "version") loadParams();
}
