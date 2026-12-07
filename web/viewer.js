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
    this.flags = { wire: false, paint: false, overhang: false, plate: true };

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
    this._checkFit();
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

  clear() { if (this.mesh) { this.scene.remove(this.mesh); this.mesh = null; } this.compare(null); }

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
    if (name === "wire") { this.clay.wireframe = this.paint.wireframe = on; }
    if (name === "paint" && this.mesh) this.mesh.material = on ? this.paint : this.clay;
    if (name === "overhang") this._applyOverhang();
    if (name === "plate") this.plate.visible = on;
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
