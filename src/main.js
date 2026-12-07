// Sri Afsar Residence: an interactive 3D model rebuilt from the approved ground- and first-floor plans.
// The geometry comes from public/plan.json (made by tools/build_plan.py from the architect's vector PDFs).
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { CSS2DRenderer, CSS2DObject } from 'three/examples/jsm/renderers/CSS2DRenderer.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/examples/jsm/postprocessing/GTAOPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { makeMaterials, setAnisotropy } from './materials.js';
import { buildStructure } from './structure.js';
import { buildFixtures } from './fixtures.js';
import { buildFurniture } from './furniture.js';
import { buildEnvironment } from './env.js';
import { createWalk } from './walk.js';
import { createBaked } from './baked.js';
import { pointInPoly } from './geom.js';

const app = document.getElementById('app');
const query = new URLSearchParams(location.search);
// a film frame or a test reads the picture back from the canvas; everyone else gets the quicker kind of canvas
const scripted = query.has('film') || !!navigator.webdriver;
// What draws the picture. A browser with graphics acceleration switched off (or a computer without a usable
// graphics chip) draws with the processor, many times more slowly: it gets a lighter picture (?lite=1 or 0 forces it).
const graphics = (() => {
  try {
    const gl = document.createElement('canvas').getContext('webgl');
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    const name = String(ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : '');
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return name;
  } catch { return ''; }
})();
const software = /swiftshader|llvmpipe|softpipe|software|basic render/i.test(graphics);
const lite = query.has('lite') ? query.get('lite') !== '0' : software && !scripted;
const renderer = new THREE.WebGLRenderer({ antialias: !lite, powerPreference: 'high-performance', preserveDrawingBuffer: scripted });
const FULL = lite ? 1 : Math.min(window.devicePixelRatio || 1, 2);
renderer.setPixelRatio(FULL);
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.95;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
// The house stands still, so the sun's shadows are drawn again only when something changes (apply() asks for it),
// and twice a second besides for whatever loads late. Drawing them on every frame cost as much as the picture.
renderer.shadowMap.autoUpdate = false;
renderer.shadowMap.needsUpdate = true;
app.appendChild(renderer.domElement);
setAnisotropy(Math.min(8, renderer.capabilities.getMaxAnisotropy()));

const labelRenderer = new CSS2DRenderer({ element: document.getElementById('labels') });
labelRenderer.setSize(window.innerWidth, window.innerHeight);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(40, window.innerWidth / window.innerHeight, 0.3, 900);
camera.position.set(98, 62, 92);
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(32, 9, 20);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI * 0.495;
controls.minDistance = 6;
controls.maxDistance = 260;

// plan camera: straight down, the front (road) at the bottom like the drawing
const ortho = new THREE.OrthographicCamera(-40, 40, 25, -25, 0.1, 400);
ortho.position.set(32, 200, 20);
ortho.up.set(0, 0, -1);
ortho.lookAt(32, 0, 20);

// soft contact shadows in corners and under furniture (ambient occlusion); off on phones to keep them fast
const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(innerWidth, innerHeight, { samples: 4, type: THREE.HalfFloatType }));
const renderPass = new RenderPass(scene, camera);
const gtao = new GTAOPass(scene, camera, innerWidth, innerHeight);
gtao.updateGtaoMaterial({ radius: 2.2, distanceExponent: 1.6, thickness: 1.5, scale: 1.0, samples: 16 });
gtao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 6, rings: 2, samples: 16 });
gtao.blendIntensity = 0.85;
// glass and water must not throw occlusion
gtao.overrideVisibility = function () {
  const cache = this._visibilityCache;
  this.scene.traverse((o) => { cache.set(o, o.visible); if (o.isPoints || o.isLine || (o.isMesh && o.material?.transparent)) o.visible = false; });
};
composer.addPass(renderPass); composer.addPass(gtao); composer.addPass(new OutputPass());
const coarse = matchMedia('(pointer: coarse)').matches;

const M = makeMaterials();
const plan = await (await fetch('plan.json')).json();
const env = buildEnvironment(scene, renderer, M, { onReady: () => document.getElementById('loading').classList.add('done') });
const { root, floors, colliders } = buildStructure(plan, M);
buildFixtures(plan, M, floors);
const furniture = buildFurniture(plan, M, floors);
scene.add(root);

// ---------------------------------------------------------------- room labels
const labels = { gf: [], ff: [] };
const fmt = (ft) => { const inch = Math.round(ft * 12 * 2) / 2; const f = Math.floor(inch / 12); const i = inch - f * 12;
  return `${f}'-${Number.isInteger(i) ? i : `${Math.floor(i)}½`}"`; };
const named = (k) => {
  // one label per room name (several faces can share a name, e.g. the living room): the biggest face carries it
  const best = new Map();
  for (const r of plan.floors[k].rooms) if (!best.has(r.name) || best.get(r.name).area < r.area) best.set(r.name, r);
  return [...best.values()];
};
for (const k of ['gf', 'ff']) {
  for (const r of named(k)) {
    if (['Front yard', 'Kitchen passage'].includes(r.name)) continue;
    const el = document.createElement('div');
    el.className = 'lbl';
    const total = plan.floors[k].rooms.filter((x) => x.name === r.name).reduce((s, x) => s + x.area, 0);
    el.innerHTML = `<b>${r.name}</b><span>${fmt(r.w)} × ${fmt(r.d)}${r.rect ? '' : ' (L-shape)'}</span>`;
    const o = new CSS2DObject(el);
    o.position.set(r.label[0], plan.levels[k] + 0.5, r.label[1]);
    o.userData.room = r;
    floors[k].add(o);
    labels[k].push(o);
  }
}

// ---------------------------------------------------------------- staying smooth on a slower computer
// When frames come slowly the picture is drawn with fewer pixels (a little softer, much quicker); when there is
// time to spare it goes back up. Press P for a readout. ?pace=0 keeps full sharpness, as do tests and the film.
const pace = (() => {
  const on = query.has('pace') ? query.get('pace') !== '0' : !scripted;
  const SLOW = 42, QUICK = 57;               // frames a second: below SLOW go down, above QUICK try going up
  let ratio = FULL, times = [], sum = 0, hold = 2, fps = 0;
  let lowered = null;                        // { from, fps }: the last step down, to see whether it helped
  let trial = null;                          // the sharpness before a step up that is on trial
  let stuck = false;                         // fewer pixels did not help (the slow part is elsewhere): stop lowering
  let wait = 0, backoff = 15000;             // no step up before `wait` (ms); longer after each one that failed
  const el = document.getElementById('fps');
  // the graphics chip's name without the browser's wrapping, e.g. "Intel(R) UHD Graphics 620"
  const chip = software ? 'drawn by the processor (no graphics acceleration)'
    : (graphics.replace(/^ANGLE \((?:[^,]*, )?/, '').replace(/ (Direct3D|OpenGL|Vulkan|Metal|\(0x).*$/, '').replace(/\)$/, '') || 'graphics unknown').slice(0, 60);
  const set = (r) => { ratio = r; renderer.setPixelRatio(r); composer.setPixelRatio(r); };
  const settle = (s) => { hold = Math.max(hold, s); times = []; sum = 0; lowered = trial = null; stuck = false; };
  addEventListener('keydown', (e) => { if (e.key.toLowerCase() === 'p' && !e.ctrlKey && !e.metaKey && !e.altKey) el.hidden = !el.hidden; });
  function frame(dt) {
    if (dt > 2 || document.hidden) { settle(0.5); return; }                 // the tab was away
    if (hold > 0) { hold -= dt; return; }
    times.push(dt); sum += dt;
    if (sum < 1 && times.length < 90) return;
    // the middle frame time: one long frame (a picture arriving, a program being built) does not count
    times.sort((a, b) => a - b);
    fps = 1 / times[times.length >> 1];
    times = []; sum = 0;
    if (!el.hidden) el.textContent = `${Math.round(fps)} frames a second · ${Math.round((ratio / FULL) * 100)} % sharpness · ${chip}`;
    if (!on) return;
    const now = performance.now(), least = Math.min(FULL, Math.max(0.5, 400 / innerHeight));   // never under about 400 lines
    if (trial != null) {                     // a step up stays only if the frames still come quickly
      const before = trial; trial = null;
      if (fps < 50) { set(before); wait = now + backoff; backoff = Math.min(backoff * 2, 120000); hold = 0.5; return; }
      backoff = 15000;
    }
    if (lowered) {                           // a step down stays only if it bought something
      const was = lowered; lowered = null;
      if (fps < was.fps * 1.08) { set(was.from); stuck = true; hold = 0.5; return; }
    }
    if (fps < SLOW && !stuck && ratio > least * 1.02) {
      // the time for a frame goes roughly with the number of pixels: aim a little above 60 frames a second
      lowered = { from: ratio, fps };
      set(Math.max(least, ratio * Math.min(0.9, Math.max(0.55, Math.sqrt(fps / 64)))));
      wait = now + 8000; hold = 0.5;
    } else if (fps > QUICK && ratio < FULL * 0.99 && now > wait) {
      trial = ratio;
      set(Math.min(FULL, ratio * 1.15));
      hold = 0.5;
    }
  }
  return { frame, settle, get ratio() { return ratio; }, get fps() { return fps; }, get on() { return on; } };
})();

// ---------------------------------------------------------------- state + UI
const state = { floor: 'all', view: 'orbit', labels: true, roof: true, furniture: true, night: false, hq: !coarse && !lite };
const walk = createWalk(camera, renderer.domElement, plan, colliders, { scene, onExit: () => setView('orbit') });
// the detailed model with baked light, shown in Walk by day; it loads the first time Walk is opened
const baked = createBaked({ scene, renderer, plan, coarse: coarse || lite });
const wload = document.getElementById('wload');
baked.onProgress((p) => { wload.textContent = `Loading the detailed rooms… ${Math.round(p * 100)} %`; });

// dollhouse cut: when one floor is shown, everything above ~8 ft over that floor is cut away
const cut = new THREE.Plane(new THREE.Vector3(0, -1, 0), 0);
renderer.localClippingEnabled = false;
for (const m of [M.plaster, M.paint, M.paintWarm, M.stone, M.teak, M.teakClad, M.bathWall, M.coping, M.ceiling, M.white, M.frame])
  m.side = THREE.DoubleSide;

// The simple model's pictures and shadow map are freed while the detailed model shows (two full sets can be more
// than a phone's or an older computer's graphics memory holds); three.js loads them again when the simple model is
// next drawn.
let simpleFreed = false;
function freeSimple() {
  const seen = new Set();
  for (const part of [root, env.surroundings]) {
    part.traverse((o) => {
      for (const m of [].concat(o.material || [])) {
        for (const key of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'alphaMap', 'emissiveMap']) {
          const t = m[key];
          if (t && !seen.has(t)) { seen.add(t); t.dispose(); }
        }
      }
    });
  }
  if (env.sun.shadow.map) { env.sun.shadow.map.dispose(); env.sun.shadow.map = null; }
}

function apply() {
  const f = state.floor;
  renderer.shadowMap.needsUpdate = true;
  const cutY = f === 'gf' ? plan.levels.gf + 7.8 : f === 'ff' ? plan.levels.ff + 7.8 : null;
  cut.constant = cutY ?? 0;
  renderer.clippingPlanes = cutY != null && state.view === 'orbit' ? [cut] : [];
  const walking = state.view === 'walk';
  nightByFloor.ff.visible = walking || f !== 'gf';
  floors.gf.visible = true;
  floors.ff.visible = walking || f !== 'gf';
  floors.roof.visible = walking || (f === 'all' && state.roof && state.view !== 'plan');
  for (const k of ['gf', 'ff']) {
    const show = state.labels && !walking && (state.view === 'plan' ? (f === 'all' ? k === 'ff' : k === f) : (f === 'all' ? false : k === f));
    labels[k].forEach((o) => { o.visible = show; o.element.style.display = show ? '' : 'none'; });
  }
  for (const k of Object.keys(furniture)) furniture[k].visible = state.furniture;
  document.querySelectorAll('[data-floor]').forEach((b) => b.classList.toggle('on', b.dataset.floor === f));
  document.querySelectorAll('[data-view]').forEach((b) => b.classList.toggle('on', b.dataset.view === state.view));
  document.querySelectorAll('[data-toggle]').forEach((b) => b.classList.toggle('on', !!state[b.dataset.toggle]));
  document.getElementById('walkhud').hidden = !walking;
  document.body.classList.toggle('walking', walking);
  // Walk by day: the detailed model replaces the simple one as soon as it has loaded
  const detailed = walking && !state.night && baked.ready;
  if (!detailed) baked.show(false);
  root.visible = !detailed;
  env.surroundings.visible = !detailed;
  env.sun.visible = !detailed;
  if (detailed) { baked.show(true); baked.update(0, camera, true); }
  if (detailed && !simpleFreed) freeSimple();
  simpleFreed = detailed;
  wload.hidden = !(walking && !state.night && baked.status === 'loading');
}

function setFloor(f) {
  state.floor = f;
  if (state.view === 'orbit') {
    const y = f === 'gf' ? 4 : f === 'ff' ? 15 : 9;
    controls.target.set(32, y, 20);
  }
  apply();
}

let toldSlow = false;
function setView(v) {
  if (state.view === 'walk' && v !== 'walk') walk.exit();
  state.view = v;
  pace.settle(1.5);
  if (v === 'plan' && state.floor === 'all') state.floor = 'gf';
  if (v === 'walk') {
    if (state.floor === 'all') state.floor = 'gf';
    walk.enter(state.floor === 'ff' ? 'ff' : 'gf');
    if (software && !scripted && !toldSlow) {
      toldSlow = true;
      const el = document.getElementById('wsoft');
      el.hidden = false;
      setTimeout(() => { el.hidden = true; }, 20000);
    }
    if (baked.status === 'idle') baked.load().then(apply, apply);
  }
  controls.enabled = v === 'orbit';
  resize();
  apply();
}

function setNight(on) {
  state.night = on;
  env.setNight(on);
  renderer.toneMappingExposure = on ? 1.1 : 0.95;
  nightLights.visible = on;
  M.glass.emissive?.set(on ? 0x332a18 : 0x000000);
  apply();
}

// a warm fill so rooms away from the windows are not grey-blue
const fill = new THREE.AmbientLight(0xffe2c0, 0.18); scene.add(fill);

// warm lights inside for the night view: one per labelled room, plus wall washers outside
const nightLights = new THREE.Group(); nightLights.visible = false; scene.add(nightLights);
const nightByFloor = { gf: new THREE.Group(), ff: new THREE.Group() };
for (const k of ['gf', 'ff']) {
  nightLights.add(nightByFloor[k]);
  for (const r of named(k)) {
    if (/yard|parking|utility|pool|sit-out|store|wardrobe|toilet/i.test(r.name) || r.area < 40) continue;
    const l = new THREE.PointLight(0xffc98a, 16, 20, 1.6);
    l.position.set(r.label[0], plan.levels[k] + 8.8, r.label[1]);
    nightByFloor[k].add(l);
  }
}

document.getElementById('bar').addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.floor) setFloor(b.dataset.floor);
  if (b.dataset.view) setView(b.dataset.view);
  if (b.dataset.toggle) {
    const t = b.dataset.toggle;
    if (t === 'night') setNight(!state.night); else { state[t] = !state[t]; apply(); }
  }
});

// the film: a player over the model; closing it stops the sound
{
  const box = document.getElementById('filmbox'), vid = document.getElementById('filmvid');
  const show = (on) => {
    box.hidden = !on;
    if (on) vid.play().catch(() => {}); else vid.pause();
  };
  document.getElementById('filmbtn').addEventListener('click', () => show(true));
  document.getElementById('filmclose').addEventListener('click', () => show(false));
  box.addEventListener('click', (e) => { if (e.target === box) show(false); });
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && !box.hidden) show(false); });
}

// click a floor to see the room's size
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
const info = document.getElementById('info');
renderer.domElement.addEventListener('click', (e) => {
  if (state.view === 'walk') return;
  ndc.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
  ray.setFromCamera(ndc, state.view === 'plan' ? ortho : camera);
  const hit = ray.intersectObjects([floors.gf, floors.ff].filter((g) => g.visible), true)[0];
  if (!hit) { info.hidden = true; return; }
  const k = hit.point.y > plan.levels.ff - 0.6 && floors.ff.visible ? 'ff' : 'gf';
  const r = plan.floors[k].rooms.find((x) => pointInPoly(hit.point.x, hit.point.z, x.poly));
  if (!r) { info.hidden = true; return; }
  const total = plan.floors[k].rooms.filter((x) => x.name === r.name).reduce((s, x) => s + x.area, 0);
  info.innerHTML = `<h3>${r.name}</h3>${k === 'gf' ? 'Ground floor' : 'First floor'}<br>` +
    `${fmt(r.w)} × ${fmt(r.d)} (inside the walls)<br>about ${Math.round(total)} sq ft<br>` +
    `<span class="muted">Floor: ${r.finish.replace('_', ' ')} · sizes read from the approved plan</span>`;
  info.hidden = false;
});

function resize() {
  const w = innerWidth, h = innerHeight, a = w / h;
  renderer.setSize(w, h); labelRenderer.setSize(w, h); composer.setSize(w, h);
  camera.aspect = a;
  if (state.view !== 'walk') camera.fov = a < 1 ? Math.min(72, 34 / a) : 40;
  camera.updateProjectionMatrix();
  if (state.view === 'walk') walk.resize();
  // the plan: road at the bottom on a wide screen; on a tall phone screen turned so the 64 ft side runs down it
  const portrait = a < 0.9;
  ortho.up.set(...(portrait ? [1, 0, 0] : [0, 0, -1]));
  ortho.position.set(32, 200, 20); ortho.lookAt(32, 0, 20);
  const halfH = portrait ? Math.max(35, 23 / a) : Math.max(23, 35 / a);
  ortho.left = -halfH * a; ortho.right = halfH * a; ortho.top = halfH; ortho.bottom = -halfH;
  ortho.updateProjectionMatrix();
}
addEventListener('resize', resize);
resize();
apply();

const clock = new THREE.Clock();
let shadowClock = 0;
renderer.setAnimationLoop(() => {
  const real = clock.getDelta(), dt = Math.min(real, 0.05);
  pace.frame(real);
  if ((shadowClock += real) > 0.5) { shadowClock = 0; renderer.shadowMap.needsUpdate = true; }
  if (M.water.normalMap) M.water.normalMap.offset.x += dt * 0.01, M.water.normalMap.offset.y += dt * 0.006;
  // walking takes the real time, so that a slow frame rate does not make you walk slowly
  if (state.view === 'walk') walk.update(real); else if (state.view === 'orbit') controls.update();
  const cam = state.view === 'plan' ? ortho : camera;
  baked.update(dt, camera);
  // the detailed model has its corner shadows baked in, so it skips the ambient-occlusion pass
  if (state.hq && cam === camera && !baked.shown) composer.render(); else renderer.render(scene, cam);
  labelRenderer.render(scene, cam);
});

window.__app = { THREE, scene, camera, ortho, controls, renderer, plan, floors, state, setFloor, setView, setNight, apply, env, M, walk,
  composer, gtao, furniture, colliders, nightLights, fill, baked, root, pace, graphics, lite };

// film mode (?film): a scripted camera rendered frame by frame for the walkthrough video
if (query.has('film')) {
  const { setupFilm } = await import('./film.js');
  setupFilm(window.__app);
}
