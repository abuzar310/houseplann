// Sky, sun and surroundings. The drawing's north points to +x, so the road side (+z) faces east.
// Chitradurga is at about 14.2 deg N: the sun crosses high, a little to the south (-x) for most of the year.
import * as THREE from 'three';
import { RGBELoader } from 'three/examples/jsm/loaders/RGBELoader.js';
import { box } from './geom.js';

export function sunDirection(hour, dayOfYear = 30) {
  // simple solar position: declination, hour angle, latitude 14.2 N. Returns a unit vector toward the sun in
  // model axes (x = north, y = up, z = east).
  const lat = THREE.MathUtils.degToRad(14.2);
  const decl = THREE.MathUtils.degToRad(-23.44 * Math.cos(((2 * Math.PI) / 365) * (dayOfYear + 10)));
  const H = THREE.MathUtils.degToRad((hour - 12) * 15);
  const alt = Math.asin(Math.sin(lat) * Math.sin(decl) + Math.cos(lat) * Math.cos(decl) * Math.cos(H));
  let az = Math.atan2(-Math.sin(H), Math.tan(decl) * Math.cos(lat) - Math.sin(lat) * Math.cos(H)); // from north, clockwise to east
  const north = Math.cos(az) * Math.cos(alt), east = Math.sin(az) * Math.cos(alt), up = Math.sin(alt);
  return new THREE.Vector3(north, up, east).normalize();
}

const SUN_HOUR = 9.5;     // solar time of the simple model's daylight (the detailed model in Walk is baked at 8.0)

export function buildEnvironment(scene, renderer, M, { onReady } = {}) {
  const center = new THREE.Vector3(32, 0, 20);
  const pmrem = new THREE.PMREMGenerator(renderer);
  let envTex = null, skyTex = null;
  const nightSky = new THREE.Color(0x0b1020);
  // the sky picture is the background; lighting comes from the HDR sky, or from the picture where the HDR
  // can't be served (some static hosts don't serve .hdr files)
  let ready = false;
  const done = () => { if (!ready) { ready = true; onReady?.(); } };
  const useSkyForLight = () => {
    if (envTex || !skyTex) return;
    envTex = pmrem.fromEquirectangular(skyTex).texture;
    scene.environment = envTex;
    done();
  };
  // The sky has a sun of its own, SKY_SUN_U of the way across both pictures. They are turned about the vertical
  // so that it stands on the compass bearing of the model's sun: the bright side of the sky is then the side
  // the shadows come from. (Its height stays the photo's, about 49 degrees.)
  const SKY_SUN_U = 0.6;
  const toSun = sunDirection(SUN_HOUR);
  const turn = (((Math.atan2(toSun.z, toSun.x) / (2 * Math.PI) + 0.5 - SKY_SUN_U) % 1) + 1) % 1;   // of the width, rightward
  let hdrFailed = false;
  new THREE.TextureLoader().load('assets/hdri/sky_2k.jpg', (loaded) => {
    const img = loaded.image;
    const c = document.createElement('canvas');
    c.width = img.width; c.height = img.height;
    const shift = Math.round(turn * img.width);
    const g2 = c.getContext('2d');
    g2.drawImage(img, shift, 0);
    g2.drawImage(img, shift - img.width, 0);
    loaded.dispose();
    const t = new THREE.CanvasTexture(c);
    t.mapping = THREE.EquirectangularReflectionMapping;
    t.colorSpace = THREE.SRGBColorSpace;
    skyTex = t;
    scene.background = t;
    if (hdrFailed) useSkyForLight();
  });
  new RGBELoader().load('assets/hdri/kloofendal_48d_partly_cloudy_puresky_1k.hdr', (hdr) => {
    const { data, width, height } = hdr.image;
    const n = data.length / (width * height);          // numbers per pixel
    const shift = Math.round(turn * width) * n;
    if (shift) {
      const row = new data.constructor(width * n);
      for (let y = 0; y < height; y++) {
        const line = data.subarray(y * width * n, (y + 1) * width * n);
        row.set(line.subarray(width * n - shift), 0);
        row.set(line.subarray(0, width * n - shift), shift);
        line.set(row);
      }
    }
    hdr.mapping = THREE.EquirectangularReflectionMapping;
    envTex = pmrem.fromEquirectangular(hdr).texture;
    scene.environment = envTex;
    if (!skyTex) scene.background = hdr;
    done();
  }, undefined, () => { hdrFailed = true; useSkyForLight(); });

  const sun = new THREE.DirectionalLight(0xfff1dc, 3.2);
  sun.castShadow = true;
  sun.shadow.mapSize.set(4096, 4096);
  sun.shadow.bias = -0.0002;
  sun.shadow.normalBias = 0.04;
  const sc = sun.shadow.camera;
  sc.left = -55; sc.right = 55; sc.top = 55; sc.bottom = -55; sc.near = 1; sc.far = 260;
  sun.target.position.copy(center);
  scene.add(sun, sun.target);
  const setSun = (hour) => {
    const d = sunDirection(hour);
    sun.position.copy(center).addScaledVector(d, 120);
    sun.intensity = Math.max(0, 3.4 * Math.min(1, d.y * 2.2));
  };
  setSun(SUN_HOUR);

  const hemi = new THREE.HemisphereLight(0xdfeaff, 0x8f8473, 0.35);
  scene.add(hemi);

  // ground: lawn around the plot, the road in front (east), the plot's own ground under everything
  const g = new THREE.Group(); g.name = 'surroundings';
  // lawn everywhere except under the pool tank (52-60.5 x 2.75-19.07)
  for (const [x1, z1, x2, z2] of [[-80, -60, 150, 2.75], [-80, 2.75, 52, 40], [60.5, 2.75, 150, 40], [52, 19.07, 60.5, 40]]) {
    g.add(box(x1, -0.3, z1, x2, -0.02, z2, M.lawn));
  }
  const ground2 = box(-80, -0.3, 75, 150, -0.02, 130, M.lawn); g.add(ground2);
  const road = box(-80, -0.25, 40, 150, -0.0, 75, M.asphalt); g.add(road);
  const kerb = box(-80, -0.25, 40, 150, 0.35, 41.2, M.concrete); g.add(kerb);
  // road markings
  for (let x = -76; x < 150; x += 12) g.add(box(x, 0.0, 57.3, x + 6, 0.02, 57.7, M.paint));
  // compound walls (not on the drawings: a 5 ft wall at the rear and the south side, a 4 ft wall in front with gates)
  const W = [M.stone, M.stone, M.coping, M.stone, M.stone, M.stone];
  const P = [M.paint, M.paint, M.coping, M.paint, M.paint, M.paint];
  g.add(box(0, 0, -0.5, 64, 5, 0, P));
  g.add(box(-0.5, 0, -0.5, 0, 5, 40.5, P));
  g.add(box(0, 0, 40, 44.0, 3.5, 40.5, W));
  g.add(box(48.5, 0, 40, 52.0, 3.5, 40.5, W));
  g.add(box(63.5, 0, 40, 64.0, 3.5, 40.5, W));
  // pillars + gates
  for (const x of [43.4, 48.5, 51.5, 63.2]) g.add(box(x, 0, 39.9, x + 0.8, 4.6, 40.6, [M.stone, M.stone, M.coping, M.stone, M.stone, M.stone]));
  for (let x = 52.6; x < 63.2; x += 0.55) g.add(box(x, 0.3, 40.15, x + 0.3, 4.2, 40.35, M.teak));
  g.add(box(52.3, 0.2, 40.1, 63.2, 0.45, 40.4, M.frame));
  g.add(box(52.3, 4.1, 40.1, 63.2, 4.35, 40.4, M.frame));
  for (let x = 44.4; x < 48.4; x += 0.5) g.add(box(x, 0.3, 40.15, x + 0.28, 4.0, 40.35, M.teak));
  scene.add(g);
  g.traverse((o) => { if (o.isMesh) { o.receiveShadow = true; o.castShadow = true; } });

  // night: no sky light, a dark blue sky, a little moonlight
  const moon = new THREE.DirectionalLight(0x9fb4e0, 0.0);
  moon.position.set(-40, 80, -20); scene.add(moon);
  const setNight = (on) => {
    scene.environment = on ? null : envTex;
    scene.background = on ? nightSky : skyTex;
    moon.intensity = on ? 0.35 : 0;
    hemi.intensity = on ? 0.08 : 0.35;
    setSun(on ? 19.5 : SUN_HOUR);
  };
  return { sun, hemi, setSun, setNight, surroundings: g, center };
}
