// Film mode (?film&w=1920&h=1080): a scripted camera for the walkthrough video, rendered one frame at a time.
// window.film.seek(t) puts everything (camera, floors, sun, water, light) at time t and renders that frame, so the
// same t always gives the same picture. The 3D pass carries no text: titles and room names are a separate layer.
//
// Shots are timed to a music bar of 3 s (80 bpm). Camera moves follow the archviz rules: one slow, level,
// motivated move per shot; moving through the cut (eased only half way, so it never starts or stops on a cut);
// views lead into the space they enter; the sun is never straight behind the camera.
import * as THREE from 'three';
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js';
import { VignetteShader } from 'three/examples/jsm/shaders/VignetteShader.js';
import { inRect } from './geom.js';

const BAR = 3;          // seconds per bar at 80 bpm
const EYE = 5.4;        // eye height above a floor
const GF = 1.5 + EYE, FF = 12.5 + EYE;

// one entry per shot: bars, camera keyframes [position, look-at], field of view, what is shown
export const SHOTS = [
  { id: 'aerial', bars: 3, fov: 34, title: 'establish',
    keys: [[[118, 72, 58], [32, 7, 22]], [[96, 56, 96], [32, 8, 23]], [[70, 40, 116], [32, 9, 24]]] },
  { id: 'street', bars: 2, fov: 40,
    keys: [[[66, 5.6, 72], [40, 11, 30]], [[46, 5.6, 72], [35, 11, 30]]] },
  { id: 'facade', bars: 2, fov: 42,
    keys: [[[34, 4.5, 68], [34, 11, 36]], [[34, 25, 74], [34, 18, 36]]] },
  { id: 'entry', bars: 3, fov: 58, interior: true,
    keys: [[[48.3, GF, 36.2], [47.0, 7.0, 24]], [[48.1, GF, 31.2], [40, 7.6, 25.5]], [[45.6, GF, 27.8], [31, 9.5, 28.5]]] },
  { id: 'living', bars: 3, fov: 60, interior: true,
    keys: [[[40.4, 6.2, 21.4], [28, 6.5, 32]], [[38.0, 6.6, 23.0], [30, 10.5, 35]]] },
  { id: 'dining', bars: 2, fov: 58, interior: true,
    keys: [[[24.4, GF, 20.4], [17, 4.8, 29]], [[24.2, GF, 21.4], [9, 4.8, 31]]] },
  { id: 'stair', bars: 2, fov: 60, interior: true,
    keys: [[[31.4, GF, 21.6], [27.5, 8.5, 10]], [[30.3, 7.6, 18.6], [27.5, 11, 6]]] },
  { id: 'walkway', bars: 2, fov: 60, interior: true,
    keys: [[[34.1, FF, 25.0], [34.1, 16.5, 40]], [[34.1, FF, 31.0], [31.0, 6.0, 31]]] },
  { id: 'master', bars: 2, fov: 60, interior: true,
    keys: [[[16.6, FF - 0.2, 17.6], [21, 14.6, 8]], [[15.6, FF - 0.2, 15.6], [22, 14.6, 7.6]]] },
  { id: 'sitting', bars: 2, fov: 60, interior: true,
    keys: [[[53.5, FF - 0.2, 17.2], [59.5, 13.6, 4]], [[53.3, FF - 0.4, 15.4], [60.5, 13.4, 5.5]]] },
  { id: 'balcony', bars: 2, fov: 56,
    keys: [[[52.6, FF - 0.2, 33.9], [63, 15, 39.5]], [[54.6, FF - 0.2, 33.7], [64, 15.5, 36.5]]] },
  { id: 'dollhouse-ff', bars: 2, fov: 36, floor: 'ff', labels: 'ff',
    keys: [[[34, 72, 60], [32, 12, 21.5]], [[30, 69, 58], [32, 12, 21.5]]] },
  { id: 'dollhouse-gf', bars: 2, fov: 36, floor: 'gf', labels: 'gf',
    keys: [[[30, 62, 58], [32, 1, 21.5]], [[26, 59, 56], [32, 1, 21.5]]] },
  { id: 'night', bars: 2, fov: 36, night: true, title: 'end',
    keys: [[[76, 15, 94], [32, 10, 22]], [[68, 12, 86], [32, 10, 23]]] },
];

let t0 = 0;
for (const s of SHOTS) { s.start = t0; s.end = t0 + s.bars * BAR; t0 = s.end; }
export const DURATION = t0;

// eased only half way: the camera is still moving at both ends of a shot (no start/stop on a cut)
const cine = (u) => 0.5 * u + 0.5 * (0.5 - 0.5 * Math.cos(Math.PI * u));

function pathFor(shot) {
  const P = shot.keys.map((k) => new THREE.Vector3(...k[0]));
  const L = shot.keys.map((k) => new THREE.Vector3(...k[1]));
  if (P.length === 2) {
    return { pos: (u) => P[0].clone().lerp(P[1], u), look: (u) => L[0].clone().lerp(L[1], u) };
  }
  const cp = new THREE.CatmullRomCurve3(P, false, 'centripetal');
  const cl = new THREE.CatmullRomCurve3(L, false, 'centripetal');
  return { pos: (u) => cp.getPointAt(u), look: (u) => cl.getPoint(u) };
}

export function setupFilm(app) {
  const { scene, camera, renderer, composer, gtao, plan, floors, M, state, setNight, apply, furniture } = app;
  const q = new URLSearchParams(location.search);
  const W = +q.get('w') || 1920, H = +q.get('h') || 1080;
  document.body.classList.add('film');
  renderer.setAnimationLoop(null);
  renderer.setPixelRatio(1);
  renderer.setSize(W, H);
  composer.setPixelRatio?.(1);
  composer.setSize(W, H);
  gtao.setSize?.(W, H);
  camera.aspect = W / H;
  camera.updateProjectionMatrix();

  // doors fully open so the camera passes them; the scene is static, so shadows are drawn only when the sun moves
  scene.traverse((o) => { if (o.userData.door) o.rotation.y = Math.sign(o.userData.door.open || 1) * 1.45; });
  // bedroom doors swing into the bedroom: the master bedrooms' doors open off the dining room / corridor
  scene.traverse((o) => {
    if (o.userData.door && Math.abs(o.position.x - 22.375) < 0.3 && Math.abs(o.position.z - 18.9375) < 0.3) o.rotation.y *= -1;
  });
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;

  // a soft vignette before the output pass
  const vignette = new ShaderPass(VignetteShader);
  vignette.uniforms.offset.value = 0.95;
  vignette.uniforms.darkness.value = 0.9;
  composer.insertPass(vignette, composer.passes.length - 1);

  const paths = new Map(SHOTS.map((s) => [s.id, pathFor(s)]));
  let current = null;

  const stage = (shot) => {
    if (current === shot.id) return;
    current = shot.id;
    state.view = 'orbit';
    state.labels = false;
    state.roof = true;
    state.furniture = true;
    state.floor = shot.floor || 'all';
    if (!!shot.night !== !!state.night) setNight(!!shot.night);
    else apply();
    if (app.fill) app.fill.intensity = shot.interior ? 0.42 : 0.18;
    renderer.toneMappingExposure = shot.night ? 1.25 : shot.interior ? 1.08 : 0.95;
    renderer.shadowMap.needsUpdate = true;
  };

  const shotAt = (t) => SHOTS.find((s) => t >= s.start && t < s.end) || SHOTS[SHOTS.length - 1];

  const place = (t) => {
    const shot = shotAt(t);
    stage(shot);
    const u = cine(Math.min(1, Math.max(0, (t - shot.start) / (shot.end - shot.start))));
    const p = paths.get(shot.id);
    camera.fov = shot.fov;
    camera.updateProjectionMatrix();
    camera.position.copy(p.pos(u));
    camera.up.set(0, 1, 0);
    camera.lookAt(p.look(u));
    if (M.water.normalMap) M.water.normalMap.offset.set(t * 0.01, t * 0.006);
    return shot;
  };

  // room labels for the overlay: screen positions of each room's label point on the floor shown
  const named = (k) => {
    const best = new Map();
    for (const r of plan.floors[k].rooms) if (!best.has(r.name) || best.get(r.name).area < r.area) best.set(r.name, r);
    return [...best.values()].filter((r) => !/Front yard/.test(r.name));
  };
  const labelsAt = (shot) => {
    if (!shot.labels) return [];
    const k = shot.labels, y = plan.levels[k] + 0.5;
    return named(k).map((r) => {
      const v = new THREE.Vector3(r.label[0], y, r.label[1]).project(camera);
      return { name: r.name, w: r.w, d: r.d, rect: r.rect, x: (v.x + 1) / 2 * W, y: (1 - v.y) / 2 * H };
    });
  };

  const envReady = new Promise((res) => { const check = () => (scene.environment ? res() : setTimeout(check, 100)); check(); });
  const ready = Promise.all([envReady, furniture.ready]).then(() => { renderer.shadowMap.needsUpdate = true; });

  // check every shot's path against the walls and the furniture (1 ft clear) on the floor it is on
  const validate = () => {
    const boxes = [];
    for (const k of ['gf', 'ff']) furniture[k].children.forEach((o) => boxes.push(new THREE.Box3().setFromObject(o).expandByScalar(1.0)));
    const issues = [];
    for (const s of SHOTS) {
      if (!s.interior && !['balcony'].includes(s.id)) continue;
      const p = paths.get(s.id);
      for (let i = 0; i <= 60; i++) {
        const c = p.pos(i / 60);
        const k = c.y > 12.5 ? 'ff' : 'gf';
        if (app.colliders[k].some((r) => inRect(c.x, c.z, r, 1.0))) issues.push(`${s.id} @${(i / 60).toFixed(2)}: within 1 ft of a wall (${c.x.toFixed(1)}, ${c.z.toFixed(1)})`);
        if (boxes.some((b) => b.containsPoint(c))) issues.push(`${s.id} @${(i / 60).toFixed(2)}: inside a furniture box (${c.x.toFixed(1)}, ${c.y.toFixed(1)}, ${c.z.toFixed(1)})`);
      }
    }
    return [...new Set(issues)];
  };

  window.film = {
    W, H, fps: 24, duration: DURATION, shots: SHOTS.map((s) => ({ id: s.id, start: s.start, end: s.end, title: s.title || null, labels: s.labels || null })),
    ready, validate,
    seek(t) {
      const shot = place(t);
      if (shot.night) renderer.shadowMap.needsUpdate = true;
      composer.render();
      return { shot: shot.id, labels: labelsAt(shot) };
    },
  };
}
