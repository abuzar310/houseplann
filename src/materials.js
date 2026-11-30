// Materials. Every surface has world-space UVs in feet (see geom.js), so a texture's repeat is 1 / its real size.
import * as THREE from 'three';

const loader = new THREE.TextureLoader();
const cache = new Map();
let maxAniso = 4;
export function setAnisotropy(n) { maxAniso = n; }

function tex(path, { srgb = false, size = 4, rot = 0 } = {}) {
  const key = `${path}|${size}|${rot}`;
  if (cache.has(key)) return cache.get(key);
  const t = loader.load(path);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(1 / size, 1 / size);
  t.rotation = rot;
  t.anisotropy = maxAniso;
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  cache.set(key, t);
  return t;
}

// A Poly Haven PBR set: colour + normal + ARM (AO, roughness, metalness).
function pbr(id, size, opts = {}) {
  const base = `assets/tex/${id}/`;
  const arm = tex(base + 'arm.jpg', { size, rot: opts.rot });
  const m = new THREE.MeshStandardMaterial({
    map: tex(base + 'diff.jpg', { srgb: true, size, rot: opts.rot }),
    normalMap: tex(base + 'nor.jpg', { size, rot: opts.rot }),
    roughnessMap: arm, metalnessMap: arm, aoMap: arm,
    roughness: opts.roughness ?? 1, metalness: 0,
    color: opts.color ?? 0xffffff,
    envMapIntensity: opts.env ?? 1,
  });
  m.normalScale.set(opts.normal ?? 1, opts.normal ?? 1);
  m.aoMapIntensity = 0.8;
  m.name = opts.name ?? id;
  return m;
}

function plain(color, opts = {}) {
  const m = new THREE.MeshStandardMaterial({ color, roughness: opts.roughness ?? 0.85, metalness: opts.metalness ?? 0,
    envMapIntensity: opts.env ?? 1 });
  if (opts.normal) {
    m.normalMap = tex('assets/tex/plastered_wall_04/nor.jpg', { size: opts.normalSize ?? 6 });
    m.normalScale.set(opts.normal, opts.normal);
  }
  m.name = opts.name ?? 'plain';
  return m;
}

export function makeMaterials() {
  const teakFace = new THREE.MeshStandardMaterial({
    map: tex('assets/tex/teak/teak-face.jpg', { srgb: true, size: 6 }),
    roughness: 0.55, metalness: 0, envMapIntensity: 0.9, name: 'teak',
  });
  // vertical teak cladding: the grain runs up the wall
  const teakClad = teakFace.clone();
  teakClad.map = tex('assets/tex/teak/teak-face.jpg', { srgb: true, size: 5, rot: Math.PI / 2 });
  teakClad.name = 'teak cladding';

  const waterNormals = tex('assets/tex/waternormals.jpg', { size: 10 });
  const M = {
    // walls
    plaster: plain(0xf3ece2, { roughness: 0.92, normal: 0.25, env: 0.75, name: 'plaster (inside)' }),
    paint: plain(0xf6f3ee, { roughness: 0.88, normal: 0.35, name: 'paint (outside)' }),
    paintWarm: plain(0xcfc6b8, { roughness: 0.88, normal: 0.35, name: 'paint warm grey' }),
    stone: pbr('castle_wall_slates', 4, { normal: 1.2, name: 'stone cladding' }),
    plinth: pbr('castle_wall_slates', 3, { color: 0x8a8580, normal: 1.2, name: 'plinth stone' }),
    teak: teakFace, teakClad,
    ceiling: plain(0xfbfaf7, { roughness: 0.95, name: 'ceiling' }),
    coping: plain(0x4a4642, { roughness: 0.7, name: 'coping' }),
    bathWall: pbr('floor_tiles_09', 3, { color: 0xf3f1ec, name: 'bathroom wall tiles' }),
    // floors
    wood: pbr('laminate_floor_02', 6, { name: 'wood floor' }),
    woodWarm: pbr('laminate_floor_03', 6, { name: 'warm wood floor' }),
    marble: pbr('marble_01', 6, { env: 1.2, name: 'marble' }),
    granite: pbr('granite_tile', 4, { name: 'granite' }),
    bath: pbr('floor_tiles_09', 3, { name: 'bathroom tiles' }),
    kitchen: pbr('floor_tiles_02', 5, { name: 'kitchen tiles' }),
    stoneOut: pbr('floor_tiles_04', 6, { name: 'outdoor tiles' }),
    pavers: pbr('patterned_brick_floor', 6, { name: 'pavers' }),
    lawn: pbr('leafy_grass', 6, { color: 0x9fcf72, name: 'lawn' }),
    pebble: pbr('pebble_cemented_floor', 4, { name: 'pebbles' }),
    concrete: pbr('concrete_floor_02', 10, { color: 0xf2efe9, normal: 0.6, name: 'concrete' }),
    roofTile: pbr('floor_tiles_04', 4, { color: 0xf4efe6, name: 'roof tiles' }),
    asphalt: pbr('asphalt_02', 24, { color: 0x9a9a9a, name: 'road' }),
    deck: pbr('wood_floor_deck', 5, { name: 'pool deck' }),
    rubber: plain(0x3b3d42, { roughness: 0.95, name: 'gym rubber floor' }),
    soil: plain(0x5a4332, { roughness: 1, name: 'soil' }),
    poolTile: pbr('floor_tiles_09', 2, { color: 0x8fd3e8, name: 'pool tiles' }),
    // glass, metal, water
    glass: new THREE.MeshPhysicalMaterial({ color: 0xcfe3e8, metalness: 0, roughness: 0.03, transparent: true,
      opacity: 0.22, envMapIntensity: 1.6, depthWrite: false, side: THREE.DoubleSide, name: 'glass' }),
    frame: plain(0x2b2c2e, { roughness: 0.4, metalness: 0.6, name: 'black aluminium' }),
    steel: plain(0xcfd2d4, { roughness: 0.25, metalness: 0.9, name: 'steel' }),
    water: new THREE.MeshPhysicalMaterial({ color: 0x2a9ec0, roughness: 0.04, metalness: 0, transparent: true,
      opacity: 0.78, normalMap: waterNormals, envMapIntensity: 1.4, name: 'water' }),
    // furniture basics
    fabric: plain(0xd9d2c5, { roughness: 1, name: 'fabric' }),
    fabricDark: plain(0x5b5f63, { roughness: 1, name: 'dark fabric' }),
    linen: plain(0xf3f0ea, { roughness: 1, name: 'bed linen' }),
    counter: pbr('granite_tile', 3, { color: 0x6d6b68, name: 'counter granite' }),
    white: plain(0xf4f4f2, { roughness: 0.3, name: 'white ceramic' }),
    black: plain(0x161616, { roughness: 0.35, name: 'black' }),
    leaf: plain(0x4f7a3a, { roughness: 0.8, name: 'leaf' }),
    pot: plain(0x9a7b62, { roughness: 0.8, name: 'clay pot' }),
  };
  M.water.normalScale.set(0.4, 0.4);
  return M;
}

// floor finish name (from plan.json) -> material key
export const FINISH = {
  wood: 'wood', marble: 'marble', granite: 'granite', bath: 'bath', kitchen: 'kitchen', stone_out: 'stoneOut',
  pavers: 'pavers', lawn: 'lawn', pebble: 'pebble', concrete: 'concrete', garden: 'soil', pool: 'poolTile',
  rubber: 'rubber',
};
