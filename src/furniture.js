// Furniture, room by room, placed from the rooms' real sizes (plan feet). Beds, sofas, the dining set, the kitchen,
// bathroom fittings and the gym are built here; armchairs, tables, cabinets, plants, fans and lamps are Poly Haven
// models (CC0). Everything is a suggestion to show scale and use; none of it is on the drawings.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { box } from './geom.js';

const FT = 3.28084;          // glTF models are in metres
const GF = 1.5, FF = 12.5;   // floor levels
const CEIL = { [GF]: 12.0, [FF]: 23.0 };
const R = Math.PI / 2;       // a quarter turn

let M;
const rb = (w, h, d, r, mat) => {
  const m = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 3, r), mat);
  m.castShadow = true; m.receiveShadow = true;
  return m;
};
// put a part at local (x, y, z) = its centre
const at = (o, x, y, z) => { o.position.set(x, y, z); return o; };
// a group placed at (x, y, z), turned by rot (front of every piece is +z before turning)
const piece = (x, y, z, rot, ...parts) => {
  const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.y = rot; parts.forEach((p) => p && g.add(p)); return g;
};
const lbox = (x1, y1, z1, x2, y2, z2, mat) => box(x1, y1, z1, x2, y2, z2, mat);

// ------------------------------------------------------------------ built pieces (local: centred on x, z; y = 0 floor)
function bed(w, l) {
  const g = new THREE.Group();
  g.add(lbox(-w / 2, 0, -l / 2, w / 2, 1.0, l / 2, M.teak));
  g.add(at(rb(w - 0.25, 0.75, l - 0.3, 0.12, M.linen), 0, 1.35, 0.05));
  g.add(at(rb(w - 0.1, 0.12, l * 0.62, 0.05, M.fabric), 0, 1.76, l * 0.18));
  for (const s of [-1, 1]) g.add(at(rb(w * 0.4, 0.45, 1.3, 0.2, M.linen), s * w * 0.23, 1.95, -l / 2 + 1.0));
  g.add(lbox(-w / 2 - 0.4, 0, -l / 2 - 0.3, w / 2 + 0.4, 4.2, -l / 2, M.teak));
  return g;
}

function sofa(len, depth = 3.1, mat = M.fabricDark) {
  const g = new THREE.Group();
  g.add(at(rb(len, 1.1, depth, 0.15, mat), 0, 0.75, 0));
  g.add(at(rb(len - 0.2, 1.7, 0.75, 0.25, mat), 0, 1.95, -depth / 2 + 0.38));
  for (const s of [-1, 1]) g.add(at(rb(0.6, 1.0, depth, 0.2, mat), s * (len / 2 - 0.3), 1.6, 0));
  const n = Math.max(2, Math.round((len - 1.2) / 2.6));
  for (let i = 0; i < n; i++) {
    const cw = (len - 1.2) / n;
    g.add(at(rb(cw - 0.08, 0.45, depth - 0.9, 0.18, mat), -len / 2 + 0.6 + cw * (i + 0.5), 1.5, 0.35));
  }
  for (const s of [-1, 1]) g.add(lbox(s * (len / 2 - 0.4) - 0.1, 0, -0.1, s * (len / 2 - 0.4) + 0.1, 0.25, 0.1, M.black));
  return g;
}

function rug(w, l, color) {
  const m = new THREE.MeshStandardMaterial({ color, roughness: 1 });
  return lbox(-w / 2, 0.01, -l / 2, w / 2, 0.05, l / 2, m);
}

function tvUnit(len) {
  const g = new THREE.Group();
  g.add(lbox(-len / 2, 0.4, -0.75, len / 2, 1.7, 0.75, M.teak));
  g.add(lbox(-2.2, 3.0, -0.75, 2.2, 5.5, -0.65, M.black));        // a 55" screen on the wall
  g.add(lbox(-len / 2 - 0.6, 0, -0.8, len / 2 + 0.6, 7.8, -0.75, M.teakClad)); // teak panel behind
  return g;
}

function chair(mat = M.fabric) {
  const g = new THREE.Group();
  g.add(at(rb(1.5, 0.3, 1.5, 0.08, mat), 0, 1.55, 0));
  g.add(at(rb(1.45, 1.4, 0.2, 0.08, mat), 0, 2.4, -0.68));
  for (const [x, z] of [[-0.62, -0.62], [0.62, -0.62], [-0.62, 0.62], [0.62, 0.62]]) g.add(lbox(x - 0.06, 0, z - 0.06, x + 0.06, 1.42, z + 0.06, M.teak));
  return g;
}

function diningSet(w, l, perSide) {
  const g = new THREE.Group();
  g.add(lbox(-w / 2, 2.35, -l / 2, w / 2, 2.55, l / 2, M.teak));
  for (const [x, z] of [[-w / 2 + 0.4, -l / 2 + 0.4], [w / 2 - 0.4, -l / 2 + 0.4], [-w / 2 + 0.4, l / 2 - 0.4], [w / 2 - 0.4, l / 2 - 0.4]]) {
    g.add(lbox(x - 0.15, 0, z - 0.15, x + 0.15, 2.35, z + 0.15, M.teak));
  }
  for (let i = 0; i < perSide; i++) {
    const z = -l / 2 + (l * (i + 0.5)) / perSide;
    g.add(piece(-w / 2 - 0.9, 0, z, R, chair()));
    g.add(piece(w / 2 + 0.9, 0, z, -R, chair()));
  }
  return g;
}

// kitchen run: base cabinets + granite top + wall cabinets; along local x, back at -z
function counter(len, { sink = false, hob = false, uppers = true } = {}) {
  const g = new THREE.Group();
  g.add(lbox(-len / 2, 0.3, -1, len / 2, 2.85, 1, M.white));
  g.add(lbox(-len / 2, 0, -0.9, len / 2, 0.3, 0.9, M.black));
  g.add(lbox(-len / 2, 2.85, -1, len / 2, 3.0, 1.05, M.counter));
  for (let x = -len / 2 + 2; x < len / 2 - 0.3; x += 2) g.add(lbox(x - 0.02, 0.4, 1.0, x + 0.02, 2.75, 1.02, M.black));
  if (hob) g.add(lbox(-1.2, 3.0, -0.6, 1.2, 3.05, 0.6, M.black));
  if (sink) g.add(lbox(-1.4, 2.99, -0.55, 1.4, 3.01, 0.55, M.steel));
  if (uppers) g.add(lbox(-len / 2, 5.0, -1, len / 2, 7.5, 0.2, M.teak));
  return g;
}

function island(w, l) {
  const g = new THREE.Group();
  g.add(lbox(-w / 2 + 0.2, 0.3, -l / 2 + 0.2, w / 2 - 0.2, 2.85, l / 2 - 0.2, M.teak));
  g.add(lbox(-w / 2, 2.85, -l / 2, w / 2 + 0.8, 3.0, l / 2, M.counter));
  for (let i = 0; i < 3; i++) {
    const z = -l / 2 + (l * (i + 0.5)) / 3;
    g.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.6, 0.25, 20), M.fabricDark), w / 2 + 1.6, 2.4, z));
    g.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 2.3, 8), M.steel), w / 2 + 1.6, 1.15, z));
  }
  return g;
}

function fridge() {
  const g = new THREE.Group();
  g.add(at(rb(2.6, 6.0, 2.3, 0.08, M.steel), 0, 3.0, 0));
  g.add(lbox(-0.03, 1.0, 1.15, 0.03, 5.6, 1.2, M.black));
  return g;
}

function wc() {
  const g = new THREE.Group();
  g.add(at(rb(1.25, 1.35, 1.9, 0.3, M.white), 0, 0.68, 0.25));
  g.add(at(rb(1.35, 1.4, 0.55, 0.12, M.white), 0, 1.25, -0.75));
  return g;
}

function vanity(len) {
  const g = new THREE.Group();
  g.add(lbox(-len / 2, 1.0, -0.9, len / 2, 2.7, 0.9, M.teak));
  g.add(lbox(-len / 2, 2.7, -0.9, len / 2, 2.85, 0.9, M.counter));
  g.add(at(rb(1.3, 0.35, 1.0, 0.15, M.white), 0, 3.0, 0));
  g.add(lbox(-len / 2 + 0.2, 3.6, -0.9, len / 2 - 0.2, 6.4, -0.85, M.glass));
  return g;
}

function showerGlass(len, h = 7) {
  const g = new THREE.Group();
  const gl = lbox(-len / 2, 0.1, -0.03, len / 2, h, 0.03, M.glass); gl.castShadow = false; g.add(gl);
  g.add(lbox(-len / 2, h - 0.08, -0.05, len / 2, h, 0.05, M.steel));
  return g;
}

function treadmill() {
  const g = new THREE.Group();
  g.add(lbox(-1.2, 0, -2.8, 1.2, 0.6, 2.8, M.black));
  g.add(lbox(-1.0, 0.6, -2.6, 1.0, 0.65, 2.4, M.fabricDark));
  for (const s of [-1, 1]) g.add(lbox(s * 1.1 - 0.08, 0.6, -2.7, s * 1.1 + 0.08, 4.2, -2.5, M.black));
  g.add(lbox(-1.1, 3.9, -2.9, 1.1, 4.4, -2.4, M.black));
  return g;
}

function bench() {
  const g = new THREE.Group();
  g.add(at(rb(1.2, 0.35, 4.2, 0.1, M.fabricDark), 0, 1.5, 0));
  for (const z of [-1.6, 1.6]) g.add(lbox(-0.4, 0, z - 0.1, 0.4, 1.35, z + 0.1, M.black));
  return g;
}

function lounger() {
  const g = new THREE.Group();
  g.add(lbox(-1.1, 0.6, -2.4, 1.1, 0.85, 2.0, M.teak));
  const back = lbox(-1.1, 0, 0, 1.1, 0.25, 2.2, M.teak);
  const pivot = new THREE.Group(); pivot.position.set(0, 0.8, -2.2); pivot.rotation.x = -1.0; back.position.z = -2.2; pivot.add(back);
  g.add(pivot);
  g.add(at(rb(2.0, 0.25, 4.2, 0.1, M.linen), 0, 0.98, -0.2));
  for (const [x, z] of [[-1, -2.2], [1, -2.2], [-1, 1.8], [1, 1.8]]) g.add(lbox(x - 0.08, 0, z - 0.08, x + 0.08, 0.6, z + 0.08, M.teak));
  return g;
}

function washer() {
  const g = new THREE.Group();
  g.add(at(rb(2.0, 2.8, 2.0, 0.1, M.white), 0, 1.4, 0));
  const d = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.6, 0.06, 28), M.black);
  d.rotation.x = R; d.position.set(0, 1.5, 1.02); g.add(d);
  return g;
}

function shelves(len, h = 7) {
  const g = new THREE.Group();
  for (let y = 0.4; y < h; y += 1.6) g.add(lbox(-len / 2, y, -0.75, len / 2, y + 0.1, 0.75, M.teak));
  for (const s of [-1, 1]) g.add(lbox(s * len / 2 - 0.08, 0, -0.75, s * len / 2 + 0.08, h, 0.75, M.teak));
  return g;
}

function seatCushions(parts, y) {
  const g = new THREE.Group();
  const cushion = new THREE.MeshStandardMaterial({ color: 0xc9a46a, roughness: 1 });
  for (const [x1, z1, x2, z2, h] of parts) g.add(at(rb(x2 - x1 - 0.1, 0.3, z2 - z1 - 0.1, 0.12, cushion), (x1 + x2) / 2, y + h + 0.15, (z1 + z2) / 2));
  return g;
}

function waterTank() {
  const g = new THREE.Group();
  const t = new THREE.Mesh(new THREE.CylinderGeometry(2.3, 2.3, 4.6, 32), M.black);
  t.position.y = 2.3; t.castShadow = true; g.add(t);
  return g;
}

function solar(n) {
  const g = new THREE.Group();
  const cell = new THREE.MeshStandardMaterial({ color: 0x1b2a44, roughness: 0.25, metalness: 0.4, envMapIntensity: 1.3 });
  for (let i = 0; i < n; i++) {
    const p = new THREE.Group();
    p.add(lbox(-1.6, -0.05, -3.2, 1.6, 0.05, 3.2, cell));
    p.position.set(i * 3.5, 2.6, 0); p.rotation.x = -0.28;   // tilted to the south... see the caller
    g.add(p);
    for (const z of [-2.8, 2.8]) g.add(lbox(i * 3.5 - 0.08, 0, z - 0.08, i * 3.5 + 0.08, 2.6 + (z > 0 ? -0.8 : 0.8), z + 0.08, M.steel));
  }
  return g;
}

// ------------------------------------------------------------------ models
const models = {};
async function loadModels() {
  const loader = new GLTFLoader();
  const names = ['modern_arm_chair_01', 'modern_coffee_table_01', 'modern_wooden_cabinet', 'side_table_01', 
    'potted_plant_02', 'potted_plant_04', 'ceiling_fan', 'modern_ceiling_lamp_01', 'outdoor_table_chair_set_01'];
  await Promise.all(names.map((n) => new Promise((res) => {
    const ok = (g) => {
      const s = g.scene; s.scale.setScalar(FT);
      s.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
      const b = new THREE.Box3().setFromObject(s);
      // re-centre: x/z centre at 0, bottom at 0
      const c = b.getCenter(new THREE.Vector3());
      const wrap = new THREE.Group(); s.position.set(-c.x, -b.min.y, -c.z); wrap.add(s);
      wrap.userData.size = b.getSize(new THREE.Vector3());
      models[n] = wrap; res();
    };
    // .gltf + .bin, or one .json with the data inside (for hosts that serve only common file types)
    loader.load(`assets/models/${n}/${n}_1k.gltf`, ok, undefined,
      () => loader.load(`assets/models/${n}/${n}_1k.json`, ok, undefined, () => res()));
  })));
}
const model = (n, x, y, z, rot = 0, scale = 1) => {
  if (!models[n]) return null;
  const m = models[n].clone(true); m.position.set(x, y, z); m.rotation.y = rot; m.scale.setScalar(scale);
  return m;
};
// hang from the ceiling
const hang = (n, x, ceil, z, drop = 0) => {
  if (!models[n]) return null;
  const h = models[n].userData.size.y;
  return model(n, x, ceil - h - drop, z);
};

// ------------------------------------------------------------------ the layout
export function buildFurniture(plan, materials, floors) {
  M = materials;
  const out = { gf: new THREE.Group(), ff: new THREE.Group(), roof: new THREE.Group() };
  out.gf.name = 'furniture-gf'; out.ff.name = 'furniture-ff'; out.roof.name = 'furniture-roof';
  floors.gf.add(out.gf); floors.ff.add(out.ff); floors.roof.add(out.roof);
  const add = (k, ...objs) => objs.forEach((o) => o && out[k].add(o));

  // ---------- built pieces (no download needed)
  for (const [k, y] of [['gf', GF], ['ff', FF]]) {
    // master bedroom (13.1-25.1 x 2.75-18.75): king bed, head on the stair wall
    add(k, piece(21.6, y, 9.6, -R, bed(6, 6.75)), piece(18.6, y, 9.6, 0, rug(5.5, 9, 0xb9a88f)));
    // bedroom 2 (34.4-45.9 x 2.75-18.75): queen bed, head on the left wall
    add(k, piece(38.0, y, 9.0, R, bed(5.5, 6.75)), piece(40.6, y, 9.0, 0, rug(5, 8, 0xa9b3b6)));
    // master toilet (4.75-12.75 x 12.75-18.75), door in the top wall
    add(k, piece(12.0, y, 15.0, -R, vanity(3.2)), piece(5.7, y, 14.3, R, wc()), piece(6.4, y, 16.4, 0, showerGlass(3.3)));
    // bedroom 2 toilet (46.25-51.25 x 2.75-10.25), door in the bottom wall
    add(k, piece(50.4, y, 8.8, -R, wc()), piece(50.4, y, 5.4, -R, vanity(2.8)), piece(47.6, y, 4.9, 0, showerGlass(2.7)));
    // the two wardrobes' far walls: drawers
    add(k, piece(48.75, y, 18.3, Math.PI, shelves(3.5, 7.5)));
  }
  // ground floor
  add('gf',
    // kitchen: counter on the side wall (under the window) and the front wall, island, fridge in the passage
    piece(5.75, GF, 30.1, R, counter(10.0, { sink: true })), piece(10.75, GF, 34.75, Math.PI, counter(6.0, { hob: true })),
    piece(9.6, GF, 28.8, 0, island(3.0, 5.0)), piece(6.1, GF, 23.0, R, fridge()),
    // store: shelves
    piece(12.4, GF, 19.9, 0, shelves(4.2)),
    // dining: teak table for 6
    piece(20.1, GF, 25.8, 0, diningSet(3.4, 6.6, 3)),
    // living: TV wall on the left, L-sofa facing it, coffee table, rug
    piece(26.3, GF, 29.7, R, tvUnit(7.0)), piece(34.8, GF, 29.7, -R, sofa(9.0)), piece(31.9, GF, 34.0, Math.PI, sofa(5.5)),
    piece(31.0, GF, 29.7, 0, rug(8.5, 9.5, 0xd8cdb8)),
    // utility: washer and a sink
    piece(1.6, 1.0, 27.0, R, washer()), piece(1.6, 1.0, 31.5, R, counter(3.5, { sink: true, uppers: false })),
    // under the stair landing: storage
    piece(29.7, GF, 3.6, 0, shelves(7.5, 5.0)),
  );
  // first floor
  add('ff',
    // bedroom 3 (4.75-19.75 x 24.5-35.75): queen bed, head on the top wall
    piece(10.8, FF, 28.3, 0, bed(5.5, 6.75)), piece(10.8, FF, 31.0, 0, rug(6, 7, 0xc8b8a0)),
    // bedroom 3 toilet (4.75-12.75 x 19.1-24.1), door on its right wall
    piece(5.7, FF, 22.9, R, wc()), piece(8.8, FF, 19.95, 0, vanity(3.0)), piece(6.6, FF, 21.0, R, showerGlass(1.9)),
    // gym (20.1-25.1 x 31.5-39.25)
    piece(22.6, FF, 35.6, 0, treadmill()), piece(22.6, FF, 32.6, R, bench()),
    // family lounge (52-61.75 x 19.1-30.75): TV on the left wall, sofa facing it
    piece(52.8, FF, 27.3, R, tvUnit(5.5)), piece(59.6, FF, 27.0, -R, sofa(7.5)), piece(56.6, FF, 27.1, 0, rug(5.5, 7, 0xbfae95)),
    // cubical sitting: cushions on the seat steps
    seatCushions([[52.0, 2.75, 61.75, 4.75, 1.5], [52.0, 4.75, 59.75, 5.75, 1.0], [52.0, 5.75, 58.75, 6.75, 0.5],
      [59.75, 4.75, 61.75, 18.75, 1.5], [58.75, 5.75, 59.75, 18.75, 1.0], [57.75, 6.75, 58.75, 18.75, 0.5]], FF),
    // balcony loungers
    piece(59.5, FF, 36.0, Math.PI, lounger()), piece(62.2, FF, 36.0, Math.PI, lounger()),
  );
  // roof: water tank on the stair room, solar panels facing south (-x)
  add('roof', piece(28.0, plan.levels.roof + 9.6, 6.0, 0, waterTank()), piece(41.0, plan.levels.roof, 9.0, R, solar(3)));

  // ---------- models (loaded in the background)
  out.ready = loadModels().then(() => {
    for (const [k, y] of [['gf', GF], ['ff', FF]]) {
      const c = CEIL[y];
      add(k,
        model('side_table_01', 24.4, y, 5.6, -R), model('side_table_01', 24.4, y, 13.6, -R),
        model('side_table_01', 35.1, y, 5.4, R), model('side_table_01', 35.1, y, 12.6, R),
        model('modern_arm_chair_01', 15.0, y, 4.8, 0.6), model('potted_plant_04', 14.0, y, 17.6),
        hang('ceiling_fan', 18.6, c, 10.0), hang('ceiling_fan', 40.4, c, 10.0),
      );
    }
    add('gf',
      model('modern_coffee_table_01', 31.0, GF, 29.7, R), model('modern_arm_chair_01', 29.0, GF, 21.6, 0.4),
      model('modern_arm_chair_01', 32.4, GF, 21.6, -0.4), model('potted_plant_02', 41.4, GF, 34.6),
      model('potted_plant_02', 26.4, GF, 34.8), model('potted_plant_02', 26.6, GF, 20.4),
      model('modern_wooden_cabinet', 50.5, GF, 27.7, -R), model('potted_plant_04', 50.4, GF, 30.0),
      hang('modern_ceiling_lamp_01', 20.1, CEIL[GF], 24.3, 3.6), hang('modern_ceiling_lamp_01', 20.1, CEIL[GF], 27.3, 3.6),
      model('outdoor_table_chair_set_01', 20.5, 1.0, 35.3), model('outdoor_table_chair_set_01', 2.0, GF, 14.5, R, 0.8),
      model('potted_plant_02', 44.6, GF, 32.6), model('potted_plant_02', 51.0, 0.0, 38.6),
      model('potted_plant_02', 1.6, 1.0, 34.6),
    );
    add('ff',
      model('side_table_01', 7.4, FF, 25.4), model('side_table_01', 14.2, FF, 25.4), hang('ceiling_fan', 11.6, CEIL[FF], 30.0),
      model('modern_coffee_table_01', 56.6, FF, 27.1, R), model('modern_arm_chair_01', 57.5, FF, 21.2, 2.6),
      model('outdoor_table_chair_set_01', 46.6, FF, 37.0), model('outdoor_table_chair_set_01', 12.0, FF, 38.2, 0, 0.85),
      model('potted_plant_02', 44.4, FF, 38.8), model('potted_plant_02', 63.0, FF, 32.6), model('potted_plant_04', 24.4, FF, 19.8),
      model('potted_plant_02', 2.0, FF, 4.0), model('potted_plant_04', 2.0, FF, 17.6),
      model('modern_coffee_table_01', 55.2, FF, 12.6, 0, 0.9), model('potted_plant_02', 53.0, FF, 17.6),
      hang('modern_ceiling_lamp_01', 56.9, CEIL[FF], 25.0, 1.5),
    );
  });
  out.gf.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  out.ff.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  return out;
}
