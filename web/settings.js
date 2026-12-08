// Settings dialog: printer profiles, mesh quality, Claude, Ollama/open models, app.
import { api, state, toast, reloadSettings, refreshStatus } from "/app.js";

const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
let S = null, tab = "setup", HW = null, LIB = null, DISC = null;
const pulls = {};

function linkLabels(root) {
  // give every bare <label> in a .grid2 a 'for' pointing at its control (WCAG 1.3.1 / 4.1.2)
  root.querySelectorAll(".grid2 > label:not([for])").forEach((lab, i) => {
    let el = lab.nextElementSibling; if (!el) return;
    const ctrl = el.matches("input,select,textarea") ? el : el.querySelector("input,select,textarea");
    if (!ctrl) return;
    if (!ctrl.id) ctrl.id = `ctl_${Date.now().toString(36)}_${i}`;
    lab.htmlFor = ctrl.id;
    const extra = el.querySelectorAll("input,select,textarea");
    if (extra.length > 1) extra.forEach((x, j) => { if (!x.getAttribute("aria-label")) x.setAttribute("aria-label", `${lab.textContent.trim()} ${["X", "Y", "Z", "4", "5"][j] || j + 1}`); });
  });
  root.querySelectorAll("table.list input:not([aria-label]), table.list select:not([aria-label])").forEach(x => {
    const th = x.closest("table").querySelectorAll("th")[x.closest("td").cellIndex];
    x.setAttribute("aria-label", (th?.textContent || "value").trim() || "value");
  });
}

export async function openSettings(which) {
  S = structuredClone(await api("/api/settings"));
  tab = which || tab;
  $("#mSettings")._opener = document.activeElement;
  $("#mSettings").classList.remove("hidden");
  setTimeout(() => document.querySelector("#setTabs button.active")?.focus(), 30);
  $("#setMsg").textContent = "";
  render();
}

$$("#setTabs button").forEach(b => b.onclick = () => { collect(); tab = b.dataset.tab; render(); });
$("#btnSaveSet").onclick = async () => {
  collect();
  try { await api("/api/settings", { method: "PUT", body: S }); await reloadSettings(); refreshStatus(true);
    $("#setMsg").textContent = "Saved."; toast("Settings saved"); } catch (e) { toast(e.message, true); }
};

const num = (id, v, step = "any") => `<input type="number" id="${id}" value="${esc(v)}" step="${step}">`;
const txt = (id, v, ph = "") => `<input id="${id}" value="${esc(v)}" placeholder="${esc(ph)}" style="width:100%">`;
const val = id => document.getElementById(id)?.value;
const fval = id => parseFloat(val(id));

function render() {
  $$("#setTabs button").forEach(b => b.classList.toggle("active", b.dataset.tab === tab));
  const body = $("#setBody");
  if (tab === "setup") { body.innerHTML = setupTab(); }
  if (tab === "printer") body.innerHTML = printerTab();
  if (tab === "mesh") body.innerHTML = meshTab();
  if (tab === "claude") body.innerHTML = claudeTab();
  if (tab === "ollama") body.innerHTML = ollamaTab();
  if (tab === "app") body.innerHTML = appTab();
  wire();
  linkLabels(body);
}

// ---- printer ----
function printerTab() {
  const p = S.printers.find(x => x.id === S.active_printer) || S.printers[0];
  return `
  <fieldset><legend>Active printer</legend>
    <div style="display:flex;gap:8px;align-items:center">
      <select id="pSel" aria-label="Active printer">${S.printers.map(x => `<option value="${x.id}" ${x.id === p.id ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select>
      <button id="pDup">Duplicate</button><button id="pNew">Custom printer…</button>
      <select id="pLib" aria-label="Add a printer from the library"><option value="">+ Add from library…</option></select>
      <button id="pDel" class="danger" ${S.printers.length < 2 ? "disabled" : ""}>Delete</button>
    </div></fieldset>
  <fieldset><legend>Profile: used for the build-volume box, fit checks, auto-shrink and AI design rules</legend>
    <div class="grid2">
      <label>Name</label>${txt("pName", p.name)}
      <label>Build volume X × Y × Z (mm)</label><div class="triple">${num("pX", p.volume[0])}${num("pY", p.volume[1])}${num("pZ", p.volume[2])}</div>
      <label>Nozzle (mm)</label>${num("pNoz", p.nozzle, 0.05)}
      <label>Layer height (mm)</label>${num("pLay", p.layer, 0.01)}
      <label>Min feature (mm)</label>${num("pMin", p.min_feature, 0.1)}
      <label>Max overhang (deg)</label>${num("pOv", p.max_overhang, 1)}
      <label>Default print height (mm)</label>${num("pH", p.default_height, 1)}
      <label>Material slots (colours)</label>${num("pMat", p.materials || 1, 1)}
    </div>
    <p class="hint">Models taller/wider than the volume are automatically shrunk to fit (95%) at build time. Per-project height overrides the default.</p>
  </fieldset>
  ${state.cur ? `<fieldset><legend>This project (${esc(state.meta?.title)})</legend><div class="grid2">
      <label>Print height (mm)</label>${num("prjH", state.meta?.build?.height ?? "", 1)}
      <label>Voxel size override (mm)</label>${num("prjRes", state.meta?.build?.res ?? "", 0.01)}
    </div></fieldset>` : ""}`;
}

// ---- mesh ----
function meshTab() {
  const m = S.mesh;
  return `<fieldset><legend>Meshing quality</legend><div class="grid2">
    <label>Voxel size (design mm)</label>${num("mRes", m.res, 0.01)}
    <label>Draft voxel size</label>${num("mDraft", m.draft_res, 0.05)}
    <label>Max triangles</label>${num("mFaces", m.max_faces, 50000)}
    <label>Smoothing iterations</label>${num("mSmooth", m.smooth_iters, 1)}
    <label>Draft build first (open models)</label><input type="checkbox" id="mDraftFirst" ${m.draft_first ? "checked" : ""}>
  </div><p class="hint">0.15 mm ≈ 0.18 mm at 70 mm print height: finer than a 0.4 nozzle resolves. Smaller = slower and larger files. 900k triangles ≈ 45 MB STL.</p></fieldset>`;
}

// ---- usage windows (from the CLIs' own rate-limit reports) ----
function usageLine(pid) {
  const u = state.status?.usage?.[pid];
  if (!u) return "";
  if (u.blocked) return `<div class="hint"><span class="tag warn">usage limit</span> ${u.window ? esc(u.window) + " window · " : ""}resets ${esc(u.resets_label || "time unknown")}</div>`;
  if (u.utilization != null) return `<div class="hint">${Math.round(u.utilization)}% of the ${esc(u.window || "usage")} window used${u.resets_label ? ` · resets ${esc(u.resets_label)}` : ""}</div>`;
  return "";
}

// ---- claude ----
function claudeTab() {
  const c = state.status?.claude || {}, cfg = S.ai.claude;
  return `<fieldset><legend>Connection</legend><div class="grid2">
      <label>Status</label><div><span class="tag ${c.connected ? "ok" : "warn"}">${c.connected ? "connected" : "not connected"}</span>
        ${c.version ? `<span class="tag">v${esc(c.version)}</span>` : ""}${c.auth_method ? `<span class="tag">${esc(c.auth_method)}</span>` : ""}${usageLine("claude")}</div>
      <label>CLI path</label><div class="hint">${esc(c.path || "not found: install Claude Code, then run `claude` once to log in")}</div>
      <label></label><div><button id="cTest">Test connection</button> ${state.cur ? `<button id="cReset">Reset this project's Claude session</button>` : ""}</div>
    </div></fieldset>
    <fieldset><legend>Behaviour</legend><div class="grid2">
      <label>Default provider</label><select id="aDef">${["claude", "ollama", "openai"].map(p => `<option ${S.ai.default_provider === p ? "selected" : ""}>${p}</option>`).join("")}</select>
      <label>Claude model</label>${txt("cModel", cfg.model, "blank = CLI default (e.g. opus, sonnet)")}
      <label>Permission mode</label><select id="cPerm">${["acceptEdits", "default", "plan"].map(m => `<option ${cfg.permission_mode === m ? "selected" : ""}>${m}</option>`).join("")}</select>
      <label>Extra CLI args</label>${txt("cExtra", cfg.extra_args, "e.g. --max-turns 40")}
    </div><p class="hint">Claude runs headless in the project folder and may only edit files and run <code>python hs.py build/snap/info</code>. Conversations resume per project.</p></fieldset>`;
}

// ---- ollama ----
function ollamaTab() {
  const o = S.ai.ollama;
  const eps = o.endpoints.map((e, i) => {
    const s = state.status?.ollama?.find(x => x.id === e.id);
    return `<tr data-i="${i}"><td><input class="eName" value="${esc(e.name)}" style="width:130px"></td>
      <td><input class="eUrl" value="${esc(e.url)}" style="width:210px"></td>
      <td><input class="eFb" value="${esc(e.fallback_url || "")}" placeholder="optional" style="width:190px"></td>
      <td>${s ? `<span class="tag ${s.online ? "ok" : "warn"}">${s.online ? `online ${s.latency_ms}ms` : "offline"}</span>${s.version ? `<span class="tag">v${esc(s.version)}</span>` : ""}` : ""}</td>
      <td><input type="radio" name="eAct" value="${esc(e.id)}" ${o.active_endpoint === e.id ? "checked" : ""} title="default endpoint"></td>
      <td><button class="eDel danger">✕</button></td></tr>`;
  }).join("");
  return `<fieldset><legend>Ollama endpoints (local or remote over Tailscale)</legend>
    <table class="list"><tr><th>Name</th><th>URL</th><th>Fallback URL</th><th>Status</th><th>Default</th><th></th></tr>${eps}</table>
    <div style="margin-top:8px"><button id="eAdd">Add endpoint</button> <button id="eRefresh">Refresh status</button></div></fieldset>
  <fieldset><legend>Models on <select id="mEp" aria-label="Endpoint to list models from">${o.endpoints.map(e => `<option value="${e.id}" ${e.id === o.active_endpoint ? "selected" : ""}>${esc(e.name)}</option>`).join("")}</select></legend>
    <div id="modelTable" class="hint">Loading…</div>
    <div style="display:flex;gap:6px;margin-top:10px"><input id="pullName" placeholder="model to pull, e.g. qwen3.6:35b" style="flex:1"><button id="pullBtn">Pull</button></div>
    <div id="pullStatus" class="hint" style="margin-top:6px"></div>
    <p class="hint"><b>Recommended for an ASUS GX10 (GB10, 128 GB unified memory):</b></p>
    <table class="list">${(state.status?.recommended || []).map(r => `<tr><td><code>${esc(r.name)}</code></td><td>${esc(r.role)}</td><td>~${r.size_gb} GB</td><td>${r.vision ? '<span class="tag acc">vision</span>' : ""}</td><td><button class="recPull" data-m="${esc(r.name)}">Pull</button></td></tr>`).join("")}</table>
  </fieldset>
  <fieldset><legend>Generation</legend><div class="grid2">
    <label>Default model</label>${txt("oModel", o.model)}
    <label>Context window (num_ctx)</label>${num("oCtx", o.num_ctx, 1024)}
    <label>Temperature</label>${num("oTemp", o.temperature, 0.05)}
    <label>Keep alive</label>${txt("oKeep", o.keep_alive)}
    <label>Build-repair rounds</label>${num("oRep", o.repair_rounds, 1)}
    <label>Vision review passes</label>${num("oRev", o.review_passes, 1)}
    <label>History turns sent</label>${num("oHist", o.history_turns, 1)}
  </div></fieldset>
  <fieldset><legend>MLX on Apple Silicon (mlx_lm.server, OpenAI-compatible)</legend><div class="grid2">
    <label>Enabled</label><input type="checkbox" id="mxEn" ${S.ai.mlx.enabled ? "checked" : ""}>
    <label>Server URL</label>${txt("mxUrl", S.ai.mlx.url)}
    <label>Model</label>${txt("mxModel", S.ai.mlx.model)}
  </div><p class="hint">On a Mac: <code>pip install mlx-lm</code> then <code>mlx_lm.server --model ${esc(S.ai.mlx.model)} --port 8080</code>. Vision needs an MLX-VLM build (mlx-vlm).</p></fieldset>
  <fieldset><legend>OpenAI-compatible server (vLLM, llama.cpp, LM Studio…)</legend><div class="grid2">
    <label>Enabled</label><input type="checkbox" id="xEn" ${S.ai.openai.enabled ? "checked" : ""}>
    <label>Name</label>${txt("xName", S.ai.openai.name)}
    <label>Base URL</label>${txt("xUrl", S.ai.openai.url)}
    <label>Model</label>${txt("xModel", S.ai.openai.model)}
    <label>API key</label><input id="xKey" type="password" value="${esc(S.ai.openai.api_key)}" style="width:100%">
  </div></fieldset>`;
}

async function loadModels() {
  const ep = val("mEp"), box = $("#modelTable"); if (!box) return;
  box.innerHTML = "Loading…";
  try {
    const st = await api(`/api/ollama/${ep}/models`);
    const loaded = new Map(st.loaded.map(m => [m.name, m]));
    box.innerHTML = st.models.length ? `<table class="list"><tr><th>Model</th><th>Size</th><th>Params</th><th>Status</th><th>Caps</th><th></th></tr>${st.models.map(m => `
      <tr><td><code>${esc(m.name)}</code></td><td>${m.size_gb} GB</td><td>${esc(m.params || "")} ${esc(m.quant || "")}</td>
      <td>${loaded.has(m.name) ? `<span class="tag ok">loaded ${loaded.get(m.name).vram_gb} GB</span>` : '<span class="tag">idle</span>'}${m.name === S.ai.ollama.model ? '<span class="tag acc">default</span>' : ""}</td>
      <td>${m.vision ? '<span class="tag acc">vision</span>' : ""}${m.context ? `<span class="tag">${Math.round(m.context / 1024)}k ctx</span>` : ""}</td>
      <td><button class="mUse" data-m="${esc(m.name)}">Use</button> <button class="mDel danger" data-m="${esc(m.name)}">Delete</button></td></tr>`).join("")}</table>`
      : "No models installed on this endpoint yet: pull one below.";
    $$(".mUse").forEach(b => b.onclick = () => { S.ai.ollama.model = b.dataset.m; S.ai.ollama.active_endpoint = ep; $("#oModel").value = b.dataset.m; toast(`Default model: ${b.dataset.m} (Save to keep)`); });
    $$(".mDel").forEach(b => b.onclick = async () => {
      if (!confirm(`Delete ${b.dataset.m} from this endpoint? It would need to be re-downloaded.`)) return;
      await api(`/api/ollama/${ep}/models/${encodeURIComponent(b.dataset.m)}`, { method: "DELETE" }); loadModels();
    });
  } catch (e) { box.innerHTML = `<span class="bad-t">${esc(e.message)}</span>`; }
}

function pull(model) {
  const ep = val("mEp"); if (!model) return;
  api(`/api/ollama/${ep}/pull`, { method: "POST", body: { model } })
    .then(() => { pulls[model] = "starting"; showPulls(); }).catch(e => toast(e.message, true));
}
function showPulls() {
  const el = $("#pullStatus"); if (el) el.innerHTML = Object.entries(pulls).map(([m, s]) => `<div><code>${esc(m)}</code> ${esc(s)}</div>`).join("");
}
window.addEventListener("hs-pull", e => {
  const d = e.detail;
  pulls[d.model] = d.error ? `error: ${d.error}` : d.total ? `${d.status} ${Math.round(100 * (d.completed || 0) / d.total)}%` : d.status;
  showPulls();
  if (d.status === "done" || d.status === "success") { loadModels(); refreshStatus(true); }
});

// ---- app ----
function appTab() {
  const rt = state.settings?.app;
  return `<fieldset><legend>Server</legend><div class="grid2">
    <label>Preferred port</label>${num("aPort", S.app.preferred_port, 1)}
    <label>Fallback scan range</label><div class="triple">${num("aLo", S.app.port_range[0], 1)}${num("aHi", S.app.port_range[1], 1)}</div>
    <label>Current address</label><div class="hint">${esc(location.origin)} (local only)</div>
    <label>App window browser</label><select id="aBrowser">${["auto", "edge", "chrome", "default"].map(b => `<option ${S.app.browser === b ? "selected" : ""}>${b}</option>`).join("")}</select>
  </div><p class="hint">Port changes apply on next launch. If the preferred port is taken, the launcher picks the next free port in the range.</p></fieldset>`;
}

// ---- wiring / collect ----
function wire() {
  if (tab === "setup") wireSetup();
  if (tab === "printer") {
    $("#pSel").onchange = e => { collect(); S.active_printer = e.target.value; render(); };
    $("#pDup").onclick = () => { collect(); const p = structuredClone(S.printers.find(x => x.id === S.active_printer)); p.id = "p" + Date.now(); p.name += " copy"; S.printers.push(p); S.active_printer = p.id; render(); };
    $("#pNew").onclick = () => { collect(); const name = prompt("Printer name (you can edit all specs after adding):", "My printer"); if (!name) return;
      const p = { id: "p" + Date.now(), name, volume: [200, 200, 200], nozzle: 0.4, layer: 0.2, min_feature: 1.2, max_overhang: 45, default_height: 100, materials: 1 }; S.printers.push(p); S.active_printer = p.id; render(); };
    (async () => { LIB = LIB || await api("/api/printers/library");
      $("#pLib").insertAdjacentHTML("beforeend", LIB.printers.map(x => `<option value="${x.id}">${esc(x.brand)} ${esc(x.name)} (${x.volume.join("×")})</option>`).join(""));
      $("#pLib").onchange = e => { const x = LIB.printers.find(y => y.id === e.target.value); if (!x) return; collect();
        const p = { id: x.id + "-" + Date.now().toString(36), name: `${x.brand} ${x.name}`, volume: [...x.volume], nozzle: x.nozzle, layer: x.layer,
          min_feature: +(x.nozzle * 3).toFixed(2), max_overhang: 45, default_height: Math.min(x.volume[2] * 0.6, 120), materials: x.materials, source: x.source };
        S.printers.push(p); S.active_printer = p.id; render(); toast(`Added ${p.name}: verify specs against ${x.source}`); }; })();
    $("#pDel").onclick = () => { S.printers = S.printers.filter(x => x.id !== S.active_printer); S.active_printer = S.printers[0].id; render(); };
  }
  if (tab === "claude") {
    $("#cTest").onclick = async () => { await refreshStatus(true); render(); toast(state.status.claude.connected ? "Claude connected" : "Claude not connected", !state.status.claude.connected); };
    const r = $("#cReset"); if (r) r.onclick = async () => { await api(`/api/projects/${state.cur}/reset_session`, { method: "POST" }); toast("Session reset"); };
  }
  if (tab === "ollama") {
    $("#eAdd").onclick = () => { collect(); S.ai.ollama.endpoints.push({ id: "ep" + Date.now(), name: "New endpoint", url: "http://host:11434" }); render(); };
    $("#eRefresh").onclick = async () => { collect(); await api("/api/settings", { method: "PUT", body: S }); await refreshStatus(true); render(); };
    $$(".eDel").forEach(b => b.onclick = () => { collect(); S.ai.ollama.endpoints.splice(+b.closest("tr").dataset.i, 1); render(); });
    $("#mEp").onchange = loadModels;
    $("#pullBtn").onclick = () => pull(val("pullName").trim());
    $$(".recPull").forEach(b => b.onclick = () => pull(b.dataset.m));
    loadModels(); showPulls();
  }
}

function collect() {
  if (!S) return;
  if (tab === "setup" && $("#rGen")) {
    S.compute.routing = { gen3d: val("rGen"), depth: val("rDepth") };
    Object.assign(S.compute.gen3d, { seed: parseInt(val("gSeed")) || 0, steps: parseInt(val("gSteps")) || 12, faces: parseInt(val("gFaces")) || 200000 });
    S.ai.default_provider = val("sDefProv") || S.ai.default_provider;
    S.ai.agents.auto_build = $("#sAutoBuild").checked;
    S.ai.auto_resume = $("#sAutoResume").checked;
  }
  if (tab === "printer" && $("#pName")) {
    const p = S.printers.find(x => x.id === S.active_printer);
    Object.assign(p, { name: val("pName"), volume: [fval("pX"), fval("pY"), fval("pZ")], nozzle: fval("pNoz"),
      layer: fval("pLay"), min_feature: fval("pMin"), max_overhang: fval("pOv"), default_height: fval("pH") || null,
      materials: parseInt(val("pMat")) || 1 });
    if ($("#prjH") && state.cur) {
      const build = { ...(state.meta.build || {}) };
      const h = fval("prjH"), r = fval("prjRes");
      if (h) build.height = h; else delete build.height;
      if (r) build.res = r; else delete build.res;
      if (JSON.stringify(build) !== JSON.stringify(state.meta.build || {}))
        api(`/api/projects/${state.cur}`, { method: "PATCH", body: { build } }).then(m => state.meta = { ...state.meta, ...m });
    }
  }
  if (tab === "mesh" && $("#mRes")) Object.assign(S.mesh, { res: fval("mRes"), draft_res: fval("mDraft"), max_faces: parseInt(val("mFaces")),
    smooth_iters: parseInt(val("mSmooth")), draft_first: $("#mDraftFirst").checked });
  if (tab === "claude" && $("#cModel")) { S.ai.default_provider = val("aDef");
    Object.assign(S.ai.claude, { model: val("cModel").trim(), permission_mode: val("cPerm"), extra_args: val("cExtra") }); }
  if (tab === "ollama" && $("#oModel")) {
    $$("#setBody tr[data-i]").forEach(tr => { const e = S.ai.ollama.endpoints[+tr.dataset.i];
      e.name = tr.querySelector(".eName").value; e.url = tr.querySelector(".eUrl").value.trim(); e.fallback_url = tr.querySelector(".eFb").value.trim(); });
    const act = document.querySelector('input[name="eAct"]:checked'); if (act) S.ai.ollama.active_endpoint = act.value;
    Object.assign(S.ai.ollama, { model: val("oModel").trim(), num_ctx: parseInt(val("oCtx")), temperature: fval("oTemp"), keep_alive: val("oKeep"),
      repair_rounds: parseInt(val("oRep")), review_passes: parseInt(val("oRev")), history_turns: parseInt(val("oHist")) });
    Object.assign(S.ai.openai, { enabled: $("#xEn").checked, name: val("xName"), url: val("xUrl").trim(), model: val("xModel").trim(), api_key: val("xKey") });
    Object.assign(S.ai.mlx, { enabled: $("#mxEn").checked, url: val("mxUrl").trim(), model: val("mxModel").trim() });
  }
  if (tab === "app" && $("#aPort")) Object.assign(S.app, { preferred_port: parseInt(val("aPort")), port_range: [parseInt(val("aLo")), parseInt(val("aHi"))], browser: val("aBrowser") });
}


// ---------------------------------------------------------------- Setup tab
const NODE_INSTR = {
  "Linux / NVIDIA (incl. DGX Spark, ASUS GX10)": `# on the GPU machine (needs Tailscale + conda/Miniforge for image->3D)
git clone <this Holosmith repo> && cd holosmith/node
bash install.sh --name "My GPU box"          # add --no-gen3d to only share LLMs
# prints a holosmith://… pairing string: paste it below`,
  "macOS Apple Silicon (MLX)": `cd holosmith/node
bash install.sh --name "My Mac"              # installs TRELLIS.2 MLX port (>=24 GB unified memory)
# LLMs: pip install mlx-lm && mlx_lm.server --model mlx-community/Qwen3.6-35B-A3B-4bit --port 8080`,
  "Windows": `cd holosmith\\node
powershell -ExecutionPolicy Bypass -File install.ps1 -Name "My PC"
# shares Ollama/OpenAI-compatible LLMs; for TRELLIS.2 use WSL2 + install.sh`,
  "Test without a GPU": `cd holosmith/node && python node_server.py --stub   # fake generator to try pairing`,
};

function setupTab() {
  const st = state.status || {};
  const agents = st.agents || [];
  const nodes = st.nodes || [];
  const hw = HW;
  const gpu = hw?.nvidia?.length ? hw.nvidia.map(g => `${esc(g.name)}${g.vram_gb ? ` · ${g.vram_gb} GB` : " · unified memory"}`).join(", ") : (hw?.apple_silicon ? "Apple Silicon GPU (unified memory)" : "none detected");
  return `<div class="setup">
  <fieldset><legend>1 · This computer</legend>${hw ? `<div class="kv">
      <span>System</span><span>${esc(hw.os)} · ${esc(hw.arch)} · ${hw.cpu_cores} cores · ${hw.ram_gb ?? "?"} GB RAM</span>
      <span>GPU</span><span>${gpu}</span>
      <span>MLX</span><span>${hw.apple_silicon ? (hw.mlx_lm_installed ? "mlx-lm installed" : "not installed (pip install mlx-lm)") : "n/a (Apple Silicon only)"}</span>
      <span>ONNX providers</span><span>${esc((hw.onnx_providers || []).join(", "))}</span></div>
      <ul class="recs">${hw.recommendations.map(r => `<li>${esc(r)}</li>`).join("")}</ul>` : "Detecting hardware…"}</fieldset>

  <fieldset><legend>2 · AI agents (command-line tools, each uses its own sign-in)</legend>
    <table class="list"><tr><th>Agent</th><th>Status</th><th>Version</th><th></th></tr>
    ${agents.map(a => `<tr><td><b>${esc(a.name)}</b></td>
      <td>${a.installed ? (a.logged_in === false ? '<span class="tag warn">sign in needed</span>' : a.logged_in ? '<span class="tag ok">ready</span>' : '<span class="tag">installed</span>') : '<span class="tag">not installed</span>'}
        ${a.headless ? "" : '<span class="tag">no headless adapter</span>'}
        ${a.last_error ? `<div class="hint bad-t" title="${esc(a.last_error.when)}">last run: ${esc(a.last_error.error)}</div>` : ""}
        ${usageLine(a.id)}</td>
      <td>${esc(a.version || "")}</td>
      <td><details class="inst"><summary>${a.installed ? "help" : "install"}</summary><div class="instr">${esc(a.install)}${a.docs ? "\n" + esc(a.docs) : ""}</div></details></td></tr>`).join("")}</table>
    <div class="grid2" style="margin-top:10px"><label>Default chat provider</label>
      <select id="sDefProv">${["claude", "codex", "gemini", "agy", "copilot", "ollama", "mlx", "openai"].map(p => `<option ${S.ai.default_provider === p ? "selected" : ""}>${p}</option>`).join("")}</select>
      <label>Auto-build after agent edits</label><input type="checkbox" id="sAutoBuild" ${S.ai.agents.auto_build ? "checked" : ""}>
      <label for="sAutoResume">Auto-resume after usage limits</label><input type="checkbox" id="sAutoResume" ${S.ai.auto_resume !== false ? "checked" : ""}></div>
    <p class="hint">When a CLI's usage window closes mid-design (for example Claude's 5-hour limit), Holosmith pauses, keeps your work and the session, tells you when the window reopens, and continues automatically at that time if auto-resume is on.</p>
    <p class="hint">Holosmith never stores or sends your agent credentials: sign in once in each CLI. <button id="sAgentsRefresh">Re-check agents</button></p>
  </fieldset>

  <fieldset><legend>3 · Compute nodes: share a GPU/Mac over Tailscale or LAN</legend>
    <table class="list"><tr><th>Node</th><th>Status</th><th>Hardware</th><th>Image→3D</th><th></th></tr>
    ${nodes.map(n => { const i = n.info || {}; const g = (i.gen3d || []).filter(b => b.available).map(b => b.name).join(", ");
      const hwd = i.hardware ? `${esc(i.hardware.os || "")}${i.hardware.gpus ? " · " + esc(i.hardware.gpus.map(x => x.name).join(", ")) : ""}${i.hardware.apple_silicon ? " · Apple Silicon" : ""}` : "";
      return `<tr data-n="${esc(n.id)}"><td><b>${esc(n.name)}</b><div class="hint">${esc(n.active_url || n.url)}</div></td>
      <td>${n.online ? (n.paired ? `<span class="tag ok">online ${n.latency_ms}ms</span>` : '<span class="tag warn">not paired</span>') : '<span class="tag">offline</span>'}${n.error ? `<div class="hint">${esc(n.error)}</div>` : ""}</td>
      <td class="hint">${hwd}</td><td>${g ? `<span class="tag acc">${esc(g)}</span>` : '<span class="hint">none</span>'}${i.queue ? ` <span class="tag">queue ${i.queue}</span>` : ""}</td>
      <td><button class="nTok">Token…</button> <button class="nDel danger">✕</button></td></tr>`; }).join("") || `<tr><td colspan="5" class="hint">No compute nodes yet.</td></tr>`}</table>
    <div style="display:flex;gap:6px;margin-top:8px"><input id="nPair" placeholder="Paste pairing string (holosmith://host:47501?token=…) or host:port" style="flex:1"><button id="nAdd" class="primary">Add node</button></div>
    <div style="display:flex;gap:6px;margin-top:6px;align-items:center"><button id="nDisc">Discover on Tailscale</button><span class="hint" id="nDiscMsg"></span></div>
    <div id="nDiscList"></div>
    <details class="inst" style="margin-top:8px"><summary>How to turn a machine into a compute node</summary>
      ${Object.entries(NODE_INSTR).map(([k, v]) => `<div style="margin-top:8px"><b>${esc(k)}</b><div class="instr">${esc(v)}</div></div>`).join("")}
      <p class="hint">Nodes bind to their Tailscale address by default and require the pairing token for everything except discovery. Tokens are stored only in this computer's <code>data/secrets.json</code>.</p>
    </details>
  </fieldset>

  <fieldset><legend>4 · Routing & image→3D defaults</legend><div class="grid2">
    <label>Image→3D generator</label><select id="rGen"><option value="auto">Auto (first ready node)</option>${(S.compute.nodes || []).map(n => `<option value="${esc(n.id)}" ${S.compute.routing.gen3d === n.id ? "selected" : ""}>${esc(n.name)}</option>`).join("")}</select>
    <label>Depth estimation</label><select id="rDepth"><option value="local">This computer (ONNX: ${esc((HW?.onnx_providers || ["CPU"])[0].replace("ExecutionProvider", ""))})</option></select>
    <label>Seed</label>${num("gSeed", S.compute.gen3d.seed, 1)}
    <label>Sampling steps</label>${num("gSteps", S.compute.gen3d.steps, 1)}
    <label>Max faces from generator</label>${num("gFaces", S.compute.gen3d.faces, 10000)}
  </div></fieldset>
  <div style="display:flex;justify-content:flex-end"><button id="sFinish" class="primary">${S.compute.setup_done ? "Save setup" : "Finish setup"}</button></div>
  </div>`;
}

function wireSetup() {
  if (!HW) api("/api/setup/hardware").then(h => { HW = h; if (tab === "setup") { collect(); render(); } });
  $("#sAgentsRefresh").onclick = async () => { $("#sAgentsRefresh").textContent = "Checking…"; await refreshStatus(true); collect(); render(); };
  $("#nAdd").onclick = async () => {
    const pairing = val("nPair").trim(); if (!pairing) return;
    try { const r = await api("/api/compute/nodes", { method: "POST", body: { pairing } });
      toast(r.health.paired ? `Paired with ${r.node.name}` : r.health.online ? `${r.node.name} added: paste its token to pair` : `${r.node.name} added but offline`);
      S = structuredClone(await api("/api/settings")); await refreshStatus(true); render(); } catch (e) { toast(e.message, true); }
  };
  $("#nDisc").onclick = async () => {
    $("#nDiscMsg").textContent = "Scanning Tailscale peers…";
    try { DISC = await api("/api/compute/discover", { method: "POST" });
      $("#nDiscMsg").textContent = DISC.tailscale ? `${DISC.peers_scanned} peers scanned, ${DISC.nodes.length} node(s) found` : "Tailscale CLI not found: add nodes by address";
      $("#nDiscList").innerHTML = DISC.nodes.map((n, i) => `<div class="projitem"><div class="t">${esc(n.name)}<small>${esc(n.url)} · ${esc((n.backends || []).join(", ") || "LLM proxy")}</small></div>
        <button data-i="${i}" class="dAdd">Add + pair…</button></div>`).join("");
      $$(".dAdd").forEach(b => b.onclick = async () => { const n = DISC.nodes[+b.dataset.i];
        const token = prompt(`Pairing token for ${n.name} (printed by the node installer, or node/data/token on that machine):`);
        if (token === null) return;
        try { await api("/api/compute/nodes", { method: "POST", body: { url: n.url, fallback_url: n.fallback_url, name: n.name, token } });
          S = structuredClone(await api("/api/settings")); await refreshStatus(true); render(); } catch (e) { toast(e.message, true); } });
    } catch (e) { $("#nDiscMsg").textContent = e.message; }
  };
  $$("#setBody tr[data-n]").forEach(tr => {
    const id = tr.dataset.n;
    tr.querySelector(".nTok").onclick = async () => { const t = prompt("Pairing token (blank = unpair):"); if (t === null) return;
      await api(`/api/compute/nodes/${id}/token`, { method: "POST", body: { token: t.trim() } }); await refreshStatus(true); render(); };
    tr.querySelector(".nDel").onclick = async () => { if (!confirm("Remove this compute node from Holosmith? (The node itself keeps running.)")) return;
      await api(`/api/compute/nodes/${id}`, { method: "DELETE" }); S = structuredClone(await api("/api/settings")); await refreshStatus(true); render(); };
  });
  $("#sFinish").onclick = async () => { collect(); S.compute.setup_done = true;
    await api("/api/settings", { method: "PUT", body: S }); await reloadSettings(); toast("Setup saved"); $("#mSettings").classList.add("hidden"); };
}
