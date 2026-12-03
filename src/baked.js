// The detailed model for Walk: the styled Blender scene (the one the film was rendered from) with its light
// worked out beforehand. Made by tools/blender/export_web.py + pack_web.py; the files are in public/assets/baked/.
//   - walls, floors, ceilings and plain furniture carry a lightmap (a second UV set): the sky's light, the lamps'
//     light and everything bounced, as Cycles computed it
//   - soft furniture and plants carry the same light per vertex
//   - the sun's direct light is live: one directional light whose shadow map is drawn once, so sun patches stay
//     sharp
//   - the exposure follows where you stand (inside or outside), as a camera's would
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { pointInPoly } from './geom.js';

const FT = 0.3048, DIR = 'assets/baked/';
const OUTSIDE = /yard|parking|sit-out|balcony|porch|pool|court|utility/i;
const GROUP = /^(lm_[a-d]|vc|clear|lamps)$/;
// camera settings, matched to the film: exposure (a multiplier) and the colour temperature taken as white
const LOOK = { inside: { exposure: 0.4, kelvin: 4600 }, outside: { exposure: 0.07, kelvin: 5600 } };
const SKY = 5;           // how bright the sky picture is, in the bake's units
const REFLECT = 1.6;     // strength of sky reflections on glossy surfaces

// linear-sRGB colour of a black body, relative to daylight (6500 K): an approximation good enough for a white balance
function kelvin(k) {
  const t = k / 100;
  const r = t <= 66 ? 255 : 329.7 * (t - 60) ** -0.1332;
  const g = t <= 66 ? 99.47 * Math.log(t) - 161.12 : 288.12 * (t - 60) ** -0.0755;
  const b = t >= 66 ? 255 : t <= 19 ? 0 : 138.52 * Math.log(t - 10) - 305.04;
  const lin = (v) => { v = Math.min(255, Math.max(0, v)) / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  return [lin(r), lin(g), lin(b)];
}
function whiteBalance(k) {
  const c = kelvin(k), d = kelvin(6500);
  const g = [d[0] / c[0], d[1] / c[1], d[2] / c[2]];
  const y = 0.2126 * g[0] + 0.7152 * g[1] + 0.0722 * g[2];
  return g.map((v) => v / y);
}

const PARS = /* glsl */`
uniform vec3 uBakeGain;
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
    uVcRange: { value: 16 }, uReflect: { value: REFLECT } };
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
  const listeners = new Set();
  const tell = (p) => listeners.forEach((f) => f(p));

  function patch(m, perVertex) {
    m.defines = { ...(m.defines || {}) };
    if (perVertex) m.defines.BAKED_VERTEX = '';
    m.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, U);
      let f = shader.fragmentShader.replace('#include <common>', `#include <common>\n${PARS}`)
        .replace('#include <lights_fragment_maps>', MAPS);
      if (perVertex) f = f.replace('#include <color_fragment>', '');
      shader.fragmentShader = f;
    };
    m.customProgramCacheKey = () => `baked${perVertex ? 'V' : 'L'}`;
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
        m = new THREE.MeshBasicMaterial({ color: src.emissive.clone().multiplyScalar(src.emissiveIntensity) });
      } else if (kind === 'glass') {
        m = new THREE.MeshPhysicalMaterial({ color: 0xcfe3e8, roughness: 0.03, metalness: 0, transparent: true, opacity: 0.16,
          envMapIntensity: 2.2, depthWrite: false, side: THREE.DoubleSide });
      } else if (kind === 'water') {
        m = new THREE.MeshPhysicalMaterial({ color: src.color, roughness: 0.05, metalness: 0, transparent: true, opacity: 0.8,
          envMapIntensity: 2.0 });
      } else {
        m = src.clone();
        const lm = maps[group];
        const perVertex = !lm && !!mesh.geometry.attributes.color;
        if (lm) m.lightMap = lm;
        m.vertexColors = perVertex;
        patch(m, perVertex);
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
      o.receiveShadow = solid;
      if (kind === 'glass' || kind === 'sheer') o.renderOrder = 2;
    });
    root.add(gltf.scene);
    U.uLmLow.value = info.light.low;
    U.uLmStops.value = info.light.stops;
    U.uVcRange.value = info.vc_range;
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
  }

  const storey = (y) => (y > plan.levels.roof + 1 ? 'roof' : y > plan.levels.ff + 1 ? 'ff' : 'gf');
  function inside(pos) {
    const k = storey(pos.y);
    if (k === 'roof') return pos.x > plan.stair_room[0] && pos.x < plan.stair_room[2] && pos.z > plan.stair_room[1] && pos.z < plan.stair_room[3];
    const room = plan.floors[k].rooms.find((r) => pointInPoly(pos.x, pos.z, r.poly));
    return !!room && !OUTSIDE.test(room.name);
  }

  // every frame while shown: ease the exposure and white balance toward the place the camera is in
  function update(dt, camera, instant = false) {
    if (!shown) return;
    const want = inside(camera.position) ? LOOK.inside : LOOK.outside;
    const k = instant ? 1 : 1 - Math.exp(-dt * 2.2);
    cur.exposure *= (want.exposure / cur.exposure) ** k;
    cur.kelvin += (want.kelvin - cur.kelvin) * k;
    apply();
  }

  return {
    root, sun, load, show, update, uniforms: U, look: LOOK, current: cur,
    onProgress: (f) => { listeners.add(f); return () => listeners.delete(f); },
    get status() { return status; },
    get ready() { return status === 'ready'; },
    get shown() { return shown; },
    get info() { return info; },
  };
}
