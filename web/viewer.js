// Holosmith 3D viewer: orbit/pan/zoom, presets, build volume, overhangs, compare.
import * as THREE from "three";
import { OrbitControls } from "three/addons/OrbitControls.js";
import { STLLoader } from "three/addons/STLLoader.js";

THREE.Object3D.DEFAULT_UP.set(0, 0, 1);   // STL is Z-up

export class Viewer {
  constructor(canvas, { shadows = true } = {}) {
    this.canvas = canvas;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
    this.renderer.setClearColor(0x000000, 0);
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = shadows;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(35, 1, 0.5, 4000);
    this.camera.up.set(0, 0, 1);
    this.controls = new OrbitControls(this.camera, canvas);
    Object.assign(this.controls, { enableDamping: true, dampingFactor: 0.08, screenSpacePanning: true });
    this.size = new THREE.Vector3(60, 60, 60);
    this.faceTarget = null;
    this.overhangAngle = 45;
    this.flags = { wire: false, paint: false, overhang: false, plate: true, rulers: false };
    this.rulerUnit = "mm";
    this.parts = null;          // per-colour part meshes (paint preview)

    const s = this.scene;
    s.add(new THREE.HemisphereLight(0xfff4e6, 0x30343c, 1.1));
    const key = new THREE.DirectionalLight(0xffffff, 2.2);
    key.position.set(-80, -120, 160); key.castShadow = shadows;
    key.shadow.mapSize.set(2048, 2048);
    Object.assign(key.shadow.camera, { left: -150, right: 150, top: 150, bottom: -150, near: 10, far: 800 });
    s.add(key);
    const rim = new THREE.DirectionalLight(0xaecbff, 1.0); rim.position.set(100, 140, 60); s.add(rim);
    const fill = new THREE.DirectionalLight(0xffe2c0, 0.6); fill.position.set(120, -60, 20); s.add(fill);

    this.clay = new THREE.MeshStandardMaterial({ color: 0xd8c8b4, roughness: 0.62, vertexColors: false });
    this.paint = new THREE.MeshPhysicalMaterial({ color: 0xf0a860, roughness: 0.4, clearcoat: 0.3 });
    this.plate = new THREE.Group(); s.add(this.plate);
    this.rulers = new THREE.Group(); s.add(this.rulers);
    this.partGroup = new THREE.Group(); s.add(this.partGroup);
    this.setVolume([100, 100, 100]);

    this._ro = new ResizeObserver(() => this.resize()); this._ro.observe(canvas.parentElement || canvas);
    this.resize();
    this.renderer.setAnimationLoop(() => { this.controls.update(); this.renderer.render(s, this.camera); });
  }

  resize() {
    const el = this.canvas.parentElement || this.canvas;
    const w = el.clientWidth || 800, h = el.clientHeight || 600;
    this.renderer.setSize(w, h, false); this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
  }

  setVolume(vol) {
    this.volume = vol;
    this.plate.clear();
    const [x, y, z] = vol;
    const grid = new THREE.GridHelper(Math.max(x, y), Math.round(Math.max(x, y) / 5), 0x7a6a24, 0x2c2a1c);
    grid.rotation.x = Math.PI / 2; grid.scale.set(x / Math.max(x, y), 1, y / Math.max(x, y));
    this.plate.add(grid);
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(x * 3, y * 3), new THREE.ShadowMaterial({ opacity: 0.35 }));
    ground.receiveShadow = true; this.plate.add(ground);
    this.volBox = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(x, y, z)),
      new THREE.LineBasicMaterial({ color: 0xc9ad2a, transparent: true, opacity: 0.45 }));
    this.volBox.position.z = z / 2; this.plate.add(this.volBox);
    this.plate.visible = this.flags.plate;
    this._buildRulers();
    this._checkFit();
  }

  // ---- rulers (mm / in) along the plate's front and left edges + a vertical one ----
  setRulers(on, unit) {
    this.flags.rulers = !!on;
    if (unit) this.rulerUnit = unit;
    this._buildRulers();
  }

  _label(text, size) {
    const c = document.createElement("canvas"), ctx = c.getContext("2d");
    const px = 64; ctx.font = `600 ${px}px Lexend, system-ui, sans-serif`;
    const w = Math.ceil(ctx.measureText(text).width) + 16;
    c.width = w; c.height = px + 16;
    ctx.font = `600 ${px}px Lexend, system-ui, sans-serif`;
    ctx.fillStyle = "rgba(10,11,13,.75)"; ctx.fillRect(0, 0, c.width, c.height);
    ctx.fillStyle = "#ffe14d"; ctx.textBaseline = "middle"; ctx.fillText(text, 8, c.height / 2 + 2);
    const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true }));
    sp.scale.set(size * c.width / c.height, size, 1); sp.renderOrder = 10;
    return sp;
  }

  _buildRulers() {
    if (!this.rulers) return;
    this.rulers.traverse(o => { o.geometry?.dispose(); o.material?.map?.dispose(); o.material?.dispose(); });
    this.rulers.clear();
    this.rulers.visible = this.flags.rulers && this.flags.plate;
    if (!this.flags.rulers) return;
    const [X, Y, Z] = this.volume, big = Math.max(X, Y, Z);
    const inch = this.rulerUnit === "in", U = inch ? 25.4 : 1;
    const minor = inch ? (big > 200 ? 25.4 / 4 : 25.4 / 8) : (big > 300 ? 10 : 5);
    const label = inch ? 25.4 : (big > 200 ? 50 : 10);
    const tl = big * 0.012, lsize = big * 0.028, pts = [], gap = big * 0.012;
    const add = (a, b) => pts.push(...a, ...b);
    const axis = (len, place, dir, zero = true) => {        // place(t) -> [x,y,z] on the edge; dir = tick direction
      add(place(0), place(len));
      for (let t = 0, i = 0; t <= len + 1e-6; t = ++i * minor) {
        const isLabel = Math.abs(t / label - Math.round(t / label)) < 1e-6;
        const half = Math.abs(t / (label / 2) - Math.round(t / (label / 2))) < 1e-6;
        const L = isLabel ? tl * 2.2 : half ? tl * 1.5 : tl;
        const p = place(t); add(p, p.map((v, k) => v + dir[k] * L));
        if (isLabel && (t > 0 || zero)) {
          const sp = this._label(`${Math.round(t / U)}${t === 0 ? (inch ? " in" : " mm") : ""}`, lsize);
          sp.position.set(...p.map((v, k) => v + dir[k] * (tl * 2.2 + gap + lsize * 0.6)));
          this.rulers.add(sp);
        }
      }
    };
    axis(X, t => [-X / 2 + t, -Y / 2, 0.05], [0, -1, 0]);           // front edge, 0 at front-left
    axis(Y, t => [-X / 2, -Y / 2 + t, 0.05], [-1, 0, 0], false);    // left edge (0 is shared)
    axis(Z, t => [-X / 2, Y / 2, t], [-0.7071, 0.7071, 0], false);  // back-left upright
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
    this.rulers.add(new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color: 0xffe14d, transparent: true, opacity: 0.9 })));
  }

  // ---- paint colour + per-colour parts preview ----
  setPaint(hex) { this.paint.color.set(hex); }

  async loadParts(parts) {          // [{url, color, name}] or null
    this.clearParts();
    if (!parts?.length) return;
    const loader = new STLLoader();
    const geos = await Promise.all(parts.map(p => loader.loadAsync(p.url)));
    this.parts = parts.map((p, i) => {
      const m = new THREE.Mesh(geos[i], new THREE.MeshPhysicalMaterial({ color: p.color, roughness: 0.45, clearcoat: 0.25,
        wireframe: this.flags.wire }));
      m.castShadow = m.receiveShadow = true; m.name = p.name;
      this.partGroup.add(m);
      return m;
    });
    this._showParts();
  }

  setPartColor(i, hex) { this.parts?.[i]?.material.color.set(hex); }

  clearParts() {
    this.partGroup.traverse(o => { o.geometry?.dispose(); o.material?.dispose(); });
    this.partGroup.clear(); this.parts = null; this._showParts();
  }

  _showParts() {
    const show = !!(this.parts && this.flags.paint);
    this.partGroup.visible = show;
    if (this.mesh) this.mesh.visible = !show;
  }

  _checkFit() {
    if (!this.volBox) return;
    const over = this.mesh && [0, 1, 2].some(i => this.size.getComponent(i) > this.volume[i] + 0.01);
    this.volBox.material.color.set(over ? 0xff5050 : 0xc9ad2a);
    this.volBox.material.opacity = over ? 0.9 : 0.45;
    this.fits = !over;
  }

  async load(url) {
    const geo = await new STLLoader().loadAsync(url);
    geo.computeBoundingBox();
    if (this.mesh) { this.scene.remove(this.mesh); this.mesh.geometry.dispose(); }
    this.mesh = new THREE.Mesh(geo, this.flags.paint ? this.paint : this.clay);
    this.mesh.castShadow = this.mesh.receiveShadow = true;
    this.scene.add(this.mesh);
    this._showParts();
    geo.boundingBox.getSize(this.size);
    this._applyOverhang();
    this._checkFit();
    return { size: this.size.clone(), tris: geo.attributes.position.count / 3 };
  }

  async compare(url) {
    if (this.ghost) { this.scene.remove(this.ghost); this.ghost.geometry.dispose(); this.ghost = null; }
    if (!url) return;
    const geo = await new STLLoader().loadAsync(url);
    this.ghost = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: 0x5fd3c6, wireframe: true, transparent: true, opacity: 0.18 }));
    this.scene.add(this.ghost);
  }

  clear() { if (this.mesh) { this.scene.remove(this.mesh); this.mesh = null; } this.clearParts(); this.compare(null); }

  _applyOverhang() {
    if (!this.mesh) return;
    const geo = this.mesh.geometry;
    if (this.flags.overhang) {
      const n = geo.attributes.normal, p = geo.attributes.position, cnt = p.count;
      const col = new Float32Array(cnt * 3), thr = -Math.cos(this.overhangAngle * Math.PI / 180);
      const base = new THREE.Color(0xd8c8b4), red = new THREE.Color(0xff4040);
      for (let f = 0; f < cnt; f += 3) {
        const nz = n.getZ(f), cz = (p.getZ(f) + p.getZ(f + 1) + p.getZ(f + 2)) / 3;
        const c = (nz < thr && cz > 0.3) ? red : base;
        for (let k = 0; k < 3; k++) col.set([c.r, c.g, c.b], (f + k) * 3);
      }
      geo.setAttribute("color", new THREE.BufferAttribute(col, 3));
      this.clay.vertexColors = true; this.clay.color.set(0xffffff);
    } else {
      this.clay.vertexColors = false; this.clay.color.set(0xd8c8b4);
    }
    this.clay.needsUpdate = true;
  }

  toggle(name, on) {
    this.flags[name] = on;
    if (name === "wire") { this.clay.wireframe = this.paint.wireframe = on; this.parts?.forEach(m => m.material.wireframe = on); }
    if (name === "paint" && this.mesh) this.mesh.material = on ? this.paint : this.clay;
    if (name === "paint") this._showParts();
    if (name === "overhang") this._applyOverhang();
    if (name === "plate") { this.plate.visible = on; this.rulers.visible = on && this.flags.rulers; }
    if (name === "rulers") this.setRulers(on);
    if (name === "spin") { this.controls.autoRotate = on; this.controls.autoRotateSpeed = 2; }
  }

  setView(v, dist) {
    const sz = this.size;
    if (v === "face") {
      const t = new THREE.Vector3(...(this.faceTarget || [0, -sz.y * 0.2, sz.z * 0.7]));
      this.controls.target.copy(t);
      const r = dist || Math.max(sz.x, sz.z) * 1.15;
      this.camera.position.copy(t).add(new THREE.Vector3(0.25, -1, 0.15).normalize().multiplyScalar(r));
      this.controls.update(); return;
    }
    const t = new THREE.Vector3(0, 0, sz.z * 0.45);
    const r = dist || Math.max(sz.x, sz.y, sz.z) * 2.6;
    const dirs = { front: [0, -1, 0.12], back: [0, 1, 0.12], left: [-1, 0, 0.12], right: [1, 0, 0.12],
                   top: [0, -0.02, 1], iso: [0.75, -1, 0.7] };
    const d = new THREE.Vector3(...(dirs[v] || dirs.iso)).normalize().multiplyScalar(r);
    this.controls.target.copy(t); this.camera.position.copy(t).add(d); this.controls.update();
  }

  orbit(dTheta, dPhi) {
    const off = this.camera.position.clone().sub(this.controls.target);
    const s = new THREE.Spherical().setFromVector3(new THREE.Vector3(off.x, off.z, -off.y));
    s.theta += dTheta; s.phi = Math.min(3.1, Math.max(0.05, s.phi + dPhi));
    const v = new THREE.Vector3().setFromSpherical(s);
    this.camera.position.copy(this.controls.target).add(new THREE.Vector3(v.x, -v.z, v.y));
  }

  zoom(f) { this.camera.position.sub(this.controls.target).multiplyScalar(f).add(this.controls.target); }
}
