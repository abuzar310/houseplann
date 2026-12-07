// The detailed model for Walk: the styled Blender scene (the one the film was rendered from) with its light
// worked out beforehand. Made by tools/blender/export_web.py + pack_web.py; the files are in public/assets/baked/.
//   - walls, floors, ceilings and plain furniture carry a lightmap (a second UV set): the sky's light, the lamps'
//     light and everything bounced, as Cycles computed it
//   - soft furniture and plants carry the same light per vertex
//   - the sun's direct light is live: one directional light whose shadow map is drawn once, so sun patches stay
//     sharp
//   - the exposure and white balance follow the room you stand in, as a camera's would: the bake put a light meter
//     in every room (bake.json "rooms")
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { pointInPoly } from './geom.js';

const FT = 0.3048, DIR = 'assets/baked/';
const OUTSIDE = /yard|parking|sit-out|balcony|porch|pool|court|utility/i;
const GROUP = /^(lm_[a-d]|vc|clear|lamps)$/;
// camera settings, matched to the film: exposure (a multiplier) and the colour temperature taken as white.
// These are for a typical lamp-lit room and for open sunlight; a room's own values come from its light meter.
const LOOK = { inside: { exposure: 0.4, kelvin: 4600 }, outside: { exposure: 0.07, kelvin: 5600 } };
const SKY = 2.2;         // how bright the sky picture is, in the bake's units
const REFLECT = 1.6;     // strength of sky reflections on glossy surfaces
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

// linear-sRGB colour of a black body, relative to daylight (6500 K): an approximation good enough for a white balance
function kelvin(k) {
  const t = k / 100;
  const r = t <= 66 ? 255 : 329.7 * (t - 60) ** -0.1332;
  const g = t <= 66 ? 99.47 * Math.log(t) - 161.12 : 288.12 * (t - 60) ** -0.0755;
  const b = t >= 66 ? 255 : t <= 19 ? 0 : 138.52 * Math.log(t - 10) - 305.04;
  const lin = (v) => { v = Math.min(255, Math.max(0, v)) / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  return [lin(r), lin(g), lin(b)];
}
// the colour temperature whose red-to-blue ratio matches a light's
function temperatureOf(rgb) {
  const want = rgb[0] / Math.max(rgb[2], 1e-6);
  let lo = 1500, hi = 20000;
  for (let i = 0; i < 30; i++) {
    const mid = (lo + hi) / 2, c = kelvin(mid);
    if (c[0] / Math.max(c[2], 1e-6) > want) lo = mid; else hi = mid;
  }
  return lo;
}
function whiteBalance(k) {
  const c = kelvin(k), d = kelvin(6500);
  const g = [d[0] / c[0], d[1] / c[1], d[2] / c[2]];
  const y = 0.2126 * g[0] + 0.7152 * g[1] + 0.0722 * g[2];
  return g.map((v) => v / y);
}

const PARS = /* glsl */`
uniform vec3 uBakeGain, uFlatLight;
uniform float uLmLow, uLmStops, uVcRange, uReflect;
`;
// replaces three's lights_fragment_maps: the baked light is all the indirect light there is (no ambient, no
// sky-dome diffuse); sky reflections are dimmed where the baked light is dim, so a dark room has no bright floor
const MAPS = /* glsl */`
vec3 bakedLight = vec3( 0.0 );
#ifdef USE_LIGHTMAP
	bakedLight = uLmLow * exp2( texture2D( lightMap, vLightMapUv ).rgb * uLmStops );
#endif
#ifdef BAKED_VERTEX
	bakedLight = vColor.rgb * uVcRange;
#endif
#ifdef BAKED_FLAT
	bakedLight = uFlatLight;
#endif
#if defined( RE_IndirectDiffuse )
	irradiance = bakedLight * PI * uBakeGain;
#endif
#if defined( USE_ENVMAP ) && defined( RE_IndirectSpecular )
	radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness )
		* min( 1.0, dot( bakedLight, vec3( 0.3333 ) ) * 0.5 ) * uReflect;
#endif
`;

export function createBaked({ scene, renderer, plan, coarse = false }) {
  const root = new THREE.Group();
  root.name = 'baked';
  root.visible = false;
  // the file is in Blender metres, glTF axes (x east, y up, z south); the app is in plan feet (x north, y up, z east)
  root.rotation.y = -Math.PI / 2;
  root.scale.setScalar(1 / FT);
  scene.add(root);

  const U = { uBakeGain: { value: new THREE.Vector3(1, 1, 1) }, uLmLow: { value: 0.012 }, uLmStops: { value: 10.4 },
    uVcRange: { value: 16 }, uReflect: { value: REFLECT }, uFlatLight: { value: new THREE.Vector3(1, 1.2, 1.5) } };
  const sun = new THREE.DirectionalLight(0xffffff, 0);
  sun.visible = false;
  sun.castShadow = true;
  const size = coarse ? 2048 : 4096;
  sun.shadow.mapSize.set(size, size);
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.05;
  sun.shadow.autoUpdate = false;
  const sc = sun.shadow.camera;
  sc.left = -62; sc.right = 62; sc.top = 62; sc.bottom = -62; sc.near = 1; sc.far = 320;
  const center = new THREE.Vector3(32, 6, 22);
  sun.target.position.copy(center);
  scene.add(sun, sun.target);

  let info = null, status = 'idle', promise = null, shown = false;
  let sunLight = new THREE.Vector3(1, 1, 1);
  const cur = { exposure: LOOK.inside.exposure, kelvin: LOOK.inside.kelvin };
  let want = LOOK.inside, ripples = null;
  const lamps = [];
  const roomLook = { gf: new Map(), ff: new Map() };
  const listeners = new Set();
  const tell = (p) => listeners.forEach((f) => f(p));

  // how: 'map' (lightmap), 'vertex' (light per vertex) or 'flat' (one value for the whole surface: the pool)
  function patch(m, how) {
    m.defines = { ...(m.defines || {}) };
    if (how === 'vertex') m.defines.BAKED_VERTEX = '';
    if (how === 'flat') m.defines.BAKED_FLAT = '';
    m.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, U);
      let f = shader.fragmentShader.replace('#include <common>', `#include <common>\n${PARS}`)
        .replace('#include <lights_fragment_maps>', MAPS);
      if (how === 'vertex') f = f.replace('#include <color_fragment>', '');
      shader.fragmentShader = f;
    };
    m.customProgramCacheKey = () => `baked ${how}`;
  }

  // Each room's camera settings from its light meter. A lamp-lit room varies little (a dim bathroom is opened up
  // a bit, a room full of sun is held back a bit); outdoors varies a lot (open sun against the shaded pool).
  function readRooms() {
    for (const k of ['gf', 'ff']) {
      const meter = info.rooms && info.rooms[k];
      if (!meter) continue;
      const byName = new Map();
      plan.floors[k].rooms.forEach((r, i) => {
        const v = meter[i];
        if (!v) return;
        const L = Math.max((v[0] + v[1] + v[2]) / 3, 1e-3);
        const e = byName.get(r.name) || { area: 0, log: 0, rgb: [0, 0, 0] };
        e.area += r.area;
        e.log += r.area * Math.log(L);
        for (let c = 0; c < 3; c++) e.rgb[c] += r.area * v[c] / L;
        byName.set(r.name, e);
      });
      for (const [name, e] of byName) {
        const L = Math.exp(e.log / e.area);
        const exposure = OUTSIDE.test(name)
          ? clamp(LOOK.outside.exposure * (L / 12) ** -0.65, 0.065, LOOK.inside.exposure)
          : clamp(LOOK.inside.exposure * L ** -0.25, 0.27, 0.65);
        const kelvinWhite = clamp(6500 + 0.63 * (temperatureOf(e.rgb) - 6500), 4200, 7500);
        roomLook[k].set(name, { exposure, kelvin: kelvinWhite, light: e.rgb.map((c) => c / e.area * L) });
      }
    }
    const pool = roomLook.gf.get('Swimming pool');
    if (pool) U.uFlatLight.value.set(...pool.light);
  }

  function finish(gltf, maps) {
    const notes = info.materials || {};
    const cache = new Map();
    const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    const material = (src, group, mesh) => {
      const key = `${src.uuid}|${group}`;
      if (cache.has(key)) return cache.get(key);
      const kind = notes[src.name];
      let m;
      if (kind === 'lamp') {
        // a glowing part: its own light, a little dimmer toward its outline so that a globe reads as round
        m = new THREE.MeshStandardMaterial({ color: 0x000000, roughness: 0.35, metalness: 0,
          emissive: src.emissive.clone().multiplyScalar(src.emissiveIntensity) });
        m.onBeforeCompile = (shader) => {
          shader.fragmentShader = shader.fragmentShader.replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
            totalEmissiveRadiance *= mix( 0.5, 1.0, pow( saturate( dot( normal, normalize( vViewPosition ) ) ), 0.7 ) );`);
        };
        m.customProgramCacheKey = () => 'baked lamp';
        lamps.push({ m, base: m.emissive.clone() });
      } else if (kind === 'glass') {
        m = new THREE.MeshPhysicalMaterial({ color: 0xcfe3e8, roughness: 0.03, metalness: 0, transparent: true, opacity: 0.16,
          envMapIntensity: 2.2, depthWrite: false, side: THREE.DoubleSide });
      } else if (kind === 'water') {
        // the pool is under the first floor: it takes the light its room's meter read, and only a faint reflection
        m = new THREE.MeshStandardMaterial({ color: 0x3aa7c6, roughness: 0.08, metalness: 0, transparent: true, opacity: 0.72,
          normalMap: ripples, envMapIntensity: 0.25 });
        m.normalScale.set(0.35, 0.35);
        patch(m, 'flat');
      } else {
        m = src.clone();
        const lm = maps[group];
        const perVertex = !lm && !!mesh.geometry.attributes.color;
        if (lm) m.lightMap = lm;
        m.vertexColors = perVertex;
        patch(m, perVertex ? 'vertex' : 'map');
        m.envMapIntensity = 1;
        if (kind === 'sheer') { m.transparent = true; m.opacity = 0.6; m.depthWrite = false; m.side = THREE.DoubleSide; }
        else if (kind === 'cutout') { m.transparent = false; m.alphaTest = 0.45; m.side = THREE.DoubleSide; m.depthWrite = true; }
        else { m.transparent = false; m.depthWrite = true; }
        for (const t of [m.map, m.normalMap]) if (t) t.anisotropy = aniso;
      }
      m.name = src.name;
      m.userData.kind = kind;
      cache.set(key, m);
      return m;
    };
    gltf.scene.traverse((o) => {
      if (!o.isMesh) return;
      let group = '', p = o;
      while (p && !group) { if (GROUP.test(p.name)) group = p.name; p = p.parent; }
      let far = false; p = o;
      while (p) { if (/^noshadow/.test(p.name)) far = true; p = p.parent; }
      o.material = material(o.material, group, o);
      const kind = o.material.userData.kind;
      const solid = !['lamp', 'glass', 'water', 'sheer'].includes(kind);
      o.castShadow = solid && !far;
      o.receiveShadow = solid || kind === 'water';
      if (kind === 'glass' || kind === 'sheer') o.renderOrder = 2;
    });
    root.add(gltf.scene);
    U.uLmLow.value = info.light.low;
    U.uLmStops.value = info.light.stops;
    U.uVcRange.value = info.vc_range;
    readRooms();
    // the sun: its direction in plan axes (north, up, east), its light on a surface facing it
    const d = new THREE.Vector3(...info.sun.direction).normalize();
    sun.position.copy(center).addScaledVector(d, 170);
    sunLight = new THREE.Vector3(...info.sun.normal_irradiance);
  }

  function load() {
    if (promise) return promise;
    status = 'loading';
    promise = (async () => {
      info = await (await fetch(`${DIR}bake.json`)).json();
      const names = Object.keys(info.lightmaps);
      const parts = new Map([['model', 0], ...names.map((n) => [n, 0])]);
      const report = () => tell([...parts.values()].reduce((a, b) => a + b, 0) / parts.size);
      const texLoader = new THREE.TextureLoader();
      ripples = texLoader.load('assets/tex/waternormals.jpg');
      ripples.wrapS = ripples.wrapT = THREE.RepeatWrapping;
      ripples.repeat.set(0.6, 0.6);
      const maps = {};
      const mapsDone = Promise.all(names.map(async (n) => {
        const meta = info.lightmaps[n];
        const t = await texLoader.loadAsync(DIR + (coarse ? meta.small : meta.file));
        t.flipY = false;
        t.channel = 1;
        t.colorSpace = THREE.NoColorSpace;
        t.generateMipmaps = false;
        t.minFilter = t.magFilter = THREE.LinearFilter;
        maps[n] = t;
        parts.set(n, 1); report();
      }));
      const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
      const gltf = await loader.loadAsync(`${DIR}house.glb`, (e) => {
        if (e.total) { parts.set('model', 0.95 * e.loaded / e.total); report(); }
      });
      await mapsDone;
      finish(gltf, maps);
      parts.set('model', 1); report();
      status = 'ready';
    })().catch((err) => { status = 'failed'; console.warn('detailed model not loaded:', err); throw err; });
    return promise;
  }

  const saved = {};
  function show(on) {
    on = on && status === 'ready';
    if (on === shown) return;
    shown = on;
    root.visible = on;
    sun.visible = on;
    if (on) {
      saved.toneMapping = renderer.toneMapping;
      saved.exposure = renderer.toneMappingExposure;
      saved.sky = scene.backgroundIntensity;
      renderer.toneMapping = THREE.AgXToneMapping;
      scene.backgroundIntensity = SKY;
      sun.shadow.needsUpdate = true;
      apply();
    } else {
      renderer.toneMapping = saved.toneMapping;
      renderer.toneMappingExposure = saved.exposure;
      scene.backgroundIntensity = saved.sky;
    }
  }

  function apply() {
    const g = whiteBalance(cur.kelvin);
    U.uBakeGain.value.set(g[0], g[1], g[2]);
    const c = new THREE.Vector3(sunLight.x * g[0], sunLight.y * g[1], sunLight.z * g[2]);
    const peak = Math.max(c.x, c.y, c.z, 1e-6);
    sun.color.setRGB(c.x / peak, c.y / peak, c.z / peak);
    sun.intensity = peak;
    renderer.toneMappingExposure = cur.exposure;
    // a glowing globe outdoors: at the daylight exposure it would turn dull brown, so it keeps some of its glow
    const glow = clamp((LOOK.inside.exposure / cur.exposure) ** 0.7, 1, 4);
    for (const l of lamps) l.m.emissive.copy(l.base).multiplyScalar(glow);
  }

  const storey = (y) => (y > plan.levels.roof + 1 ? 'roof' : y > plan.levels.ff + 1 ? 'ff' : 'gf');
  // the rectangle around every ground-floor room and yard: the plot
  const plot = [Infinity, Infinity, -Infinity, -Infinity];
  for (const r of plan.floors.gf.rooms) for (const [x, z] of r.poly) {
    plot[0] = Math.min(plot[0], x); plot[1] = Math.min(plot[1], z); plot[2] = Math.max(plot[2], x); plot[3] = Math.max(plot[3], z);
  }
  const onPlot = (p) => p.x > plot[0] - 1 && p.x < plot[2] + 1 && p.z > plot[1] - 1 && p.z < plot[3] + 1;
  // the camera settings for a place; between rooms (on the stair, in a doorway) the last room's stay
  function lookAt(pos) {
    const k = storey(pos.y);
    if (k === 'roof') {
      const s = plan.stair_room;
      return pos.x > s[0] && pos.x < s[2] && pos.z > s[1] && pos.z < s[3] ? LOOK.inside : LOOK.outside;
    }
    const room = plan.floors[k].rooms.find((r) => pointInPoly(pos.x, pos.z, r.poly));
    // no room: in a doorway or on the stair the last room's settings stay; beyond the plot (the road) it is open
    // daylight, wherever you came from (a jump from a room to the road used to keep the room's exposure: all white)
    if (!room) return onPlot(pos) ? want : roomLook.gf.get('Front yard') || LOOK.outside;
    return roomLook[k].get(room.name) || (OUTSIDE.test(room.name) ? LOOK.outside : LOOK.inside);
  }

  // every frame while shown: ease the exposure and white balance toward the place the camera is in
  function update(dt, camera, instant = false) {
    if (!shown) return;
    want = lookAt(camera.position);
    const k = instant ? 1 : 1 - Math.exp(-dt * 2.2);
    cur.exposure *= (want.exposure / cur.exposure) ** k;
    cur.kelvin += (want.kelvin - cur.kelvin) * k;
    if (ripples) ripples.offset.x = (ripples.offset.x + dt * 0.012) % 1;
    apply();
  }

  return {
    root, sun, load, show, update, uniforms: U, look: LOOK, current: cur, rooms: roomLook,
    onProgress: (f) => { listeners.add(f); return () => listeners.delete(f); },
    get status() { return status; },
    get ready() { return status === 'ready'; },
    get shown() { return shown; },
    get info() { return info; },
  };
}
