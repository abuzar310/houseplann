// The house's structure from public/plan.json: plinth, walls with the drawing's door gaps, lintels, windows, doors,
// slabs with the open-to-below areas, the stair, railings, roof, parapet and the stair room.
import * as THREE from 'three';
import { box, slab, pointInPoly, inRect } from './geom.js';
import { FINISH } from './materials.js';

const OUTDOOR = new Set(['Sit-out', 'Utility', 'Parking', 'Pool corridor', 'Pool deck', 'Swimming pool', 'Pebble court',
  'Porch', 'Front yard', 'Balcony', 'Bedroom 3 sit-out']);
// floor heights of the ground-floor rooms that are not on the plinth (ft above the ground)
export const GF_ROOM_LEVEL = { 'Front yard': 0.05, Parking: 0.25, Utility: 1.0, 'Pebble court': 1.0, 'Swimming pool': 1.2 };

export function buildStructure(plan, M) {
  const L = plan.levels;
  const root = new THREE.Group(); root.name = 'house';
  const floors = { gf: new THREE.Group(), ff: new THREE.Group(), roof: new THREE.Group() };
  Object.entries(floors).forEach(([k, g]) => { g.name = k; root.add(g); });
  const colliders = { gf: [], ff: [], roof: [] };   // wall rects for walking

  const fl = plan.floors;
  const level = { gf: L.gf, ff: L.ff };
  const top = { gf: L.ff, ff: L.roof };

  // ---- is a point outside the building on this floor? (decides inside plaster vs outside finish)
  const voidIndoor = (k, x, z) => fl[k].voids.some((v) => inRect(x, z, v.r) &&
    /living|foyer|stair/i.test(v.name));
  const isOutside = (k, x, z) => {
    if (x < 0 || x > 64 || z < 0 || z > 40) return true;
    if (voidIndoor(k, x, z)) return false;
    if (fl[k].voids.some((v) => inRect(x, z, v.r))) return true;
    const room = fl[k].rooms.find((r) => pointInPoly(x, z, r.poly));
    if (!room) {
      // in a wall, a closet or the seat steps: inside; anywhere else: outside
      return !fl[k].walls.some((w) => inRect(x, z, w, 0.02)) &&
        !fl[k].fixtures.some((f) => f.r && inRect(x, z, f.r)) && !(k === 'ff' && x > 52 && x < 61.75 && z < 18.75);
    }
    return OUTDOOR.has(room.name);
  };
  const isBath = (k, x, z) => fl[k].rooms.some((r) => /toilet/i.test(r.name) && pointInPoly(x, z, r.poly));

  // facade design (modern, wood + stone): which outside face gets which finish
  const facade = (k, dir, r) => {
    const [x1, z1, x2, z2] = r;
    const front = dir === '+z' && z2 > 35;
    if (k === 'gf' && front && x2 <= 25.6) return M.stone;            // kitchen front + pebble court: stone
    if (k === 'gf' && dir === '-x' && x1 >= 14.5 && x2 <= 15.5) return M.stone; // pebble court side
    if (k === 'ff' && front && x1 >= 4 && x2 <= 25.6) return M.teakClad; // bedroom 3 + gym front: teak
    if (k === 'ff' && dir === '+x' && x1 >= 61.5) return M.paintWarm;    // north side upstairs: warm grey
    if (k === 'gf' && dir === '-z' && z1 < 2.1) return M.paintWarm;       // the rear
    if (k === 'ff' && dir === '+z' && z1 > 30.5 && z2 < 31.6 && x1 >= 42.4) return M.stone; // balcony back wall
    return M.paint;
  };

  // material for each of a wall box's 6 faces: +x, -x, +y, -y, +z, -z
  const wallMats = (k, r, y0, y1) => {
    const [x1, z1, x2, z2] = r;
    const ym = Math.min((y0 + y1) / 2, y0 + 4);
    const probe = { '+x': [x2 + 0.15, (z1 + z2) / 2], '-x': [x1 - 0.15, (z1 + z2) / 2],
      '+z': [(x1 + x2) / 2, z2 + 0.15], '-z': [(x1 + x2) / 2, z1 - 0.15] };
    const side = (dir) => {
      const [px, pz] = probe[dir];
      if (isOutside(k, px, pz)) return facade(k, dir, r);
      if (isBath(k, px, pz)) return M.bathWall;
      return M.plaster;
    };
    void ym;
    return [side('+x'), side('-x'), M.coping, M.ceiling, side('+z'), side('-z')];
  };

  // ---- walls, split around windows; lintels over door gaps
  for (const k of ['gf', 'ff']) {
    const f = fl[k];
    const y0 = level[k], y1 = top[k];
    for (const r of f.walls) {
      const wins = f.windows.filter((w) => sameBand(w, r) && w.a < (w.axis === 'x' ? r[2] : r[3]) && w.b > (w.axis === 'x' ? r[0] : r[1]));
      const mats = wallMats(k, r, y0, y1);
      if (!wins.length) {
        floors[k].add(box(r[0], y0, r[1], r[2], y1, r[3], mats));
      } else {
        const ax = wins[0].axis;
        const lo = ax === 'x' ? r[0] : r[1], hi = ax === 'x' ? r[2] : r[3];
        const cuts = wins.map((w) => [Math.max(lo, w.a), Math.min(hi, w.b), w]).sort((a, b) => a[0] - b[0]);
        let cur = lo;
        const seg = (a, b, ya, yb) => {
          if (b - a < 1e-3 || yb - ya < 1e-3) return;
          const rr = ax === 'x' ? [a, r[1], b, r[3]] : [r[0], a, r[2], b];
          floors[k].add(box(rr[0], ya, rr[1], rr[2], yb, rr[3], mats));
        };
        for (const [a, b, w] of cuts) {
          seg(cur, a, y0, y1);
          seg(a, b, y0, y0 + w.sill);
          seg(a, b, y0 + w.head, y1);
          floors[k].add(windowUnit(w, a, b, y0 + w.sill, y0 + w.head, M));
          cur = b;
        }
        seg(cur, hi, y0, y1);
      }
      colliders[k].push(r);
    }
    for (const w of f.low_walls) {
      const base = k === 'gf' ? 0 : level[k];
      const h = w.name === 'Porch side wall' ? L.gf + w.h : w.h;
      floors[k].add(box(w.r[0], base, w.r[1], w.r[2], base + h, w.r[3], [M.stone, M.stone, M.coping, M.stone, M.stone, M.stone]));
      colliders[k].push(w.r);
    }
    for (const o of f.openings) {
      const head = y0 + (o.kind === 'passage' ? plan.passage_head : plan.door_head);
      const [c1, c2] = o.band;
      const rr = o.axis === 'x' ? [o.a, c1, o.b, c2] : [c1, o.a, c2, o.b];
      const mats = wallMats(k, rr, head, y1);
      const lin = box(rr[0], head, rr[1], rr[2], y1, rr[3], mats);
      if (lin) floors[k].add(lin);
      if (o.kind === 'door' || o.kind === 'main') floors[k].add(doorUnit(o, y0, head, M, o.kind === 'main'));
      if (o.kind === 'glass' || o.kind === 'glass_side') floors[k].add(slidingDoor(o, y0, head, M));
    }
    for (const g of f.glass) floors[k].add(glassWall(g, y0, top[k], M, plan.door_head));
  }

  // ---- facade: teak fins in front of the two-storey living glass (a suggestion, not on the drawings)
  for (let i = 0; i < 9; i++) {
    const x = 27.6 + i * (12.8 / 8);
    floors.ff.add(box(x - 0.13, L.gf + 0.2, 36.55, x + 0.13, L.roof + 0.5, 37.55, M.teak));
  }

  // ---- plinth + ground-floor room floors
  for (const ring of plan.slabs.gf) {
    floors.gf.add(slab(ring.outer, ring.holes, 0, L.gf - 0.02, [M.concrete, M.concrete, M.plinth]));
  }
  for (const r of fl.gf.rooms) {
    const y = GF_ROOM_LEVEL[r.name] ?? L.gf;
    const mat = M[FINISH[r.finish]] ?? M.concrete;
    if (r.name === 'Swimming pool') continue;            // the pool is a fixture
    const base = OUTDOOR.has(r.name) || y < L.gf ? 0 : L.gf - 0.02;
    floors.gf.add(slab(r.poly, r.holes, base, y, [mat, mat, y > 0.3 ? M.plinth : mat]));
  }

  // ---- first-floor slab (with the voids cut out) + finishes, roof slab + terrace
  for (const ring of plan.slabs.ff) {
    floors.ff.add(slab(ring.outer, ring.holes, L.ff - plan.slab, L.ff - 0.02, [M.concrete, M.ceiling, M.paint]));
  }
  for (const r of fl.ff.rooms) {
    const mat = M[FINISH[r.finish]] ?? M.marble;
    floors.ff.add(slab(r.poly, r.holes, L.ff - 0.02, L.ff, [mat, M.ceiling, M.paint]));
  }
  for (const ring of plan.slabs.roof) {
    floors.roof.add(slab(ring.outer, ring.holes, L.roof - plan.slab, L.roof, [M.roofTile, M.ceiling, M.paint]));
    parapet(floors.roof, ring.outer, L.roof, L.roof + plan.parapet, M);
  }

  // ---- stair (ground -> first, first -> roof) and the stair room on the roof
  stair(floors.gf, plan, L.gf, M);
  stair(floors.ff, plan, L.ff, M);
  stairRoom(floors.roof, plan, M);

  // ---- railings
  for (const k of ['ff']) {
    for (const r of fl[k].railings) floors[k].add(railing(r, level[k], M));
  }

  root.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  return { root, floors, colliders };
}

function sameBand(w, r) {
  if (w.axis === 'x') return Math.abs(w.band[0] - r[1]) < 0.02 && Math.abs(w.band[1] - r[3]) < 0.02;
  return Math.abs(w.band[0] - r[0]) < 0.02 && Math.abs(w.band[1] - r[2]) < 0.02;
}

// window: black aluminium frame, glass, a mullion for wide ones
function windowUnit(w, a, b, ys, yh, M) {
  const g = new THREE.Group();
  const [c1, c2] = w.band;
  const mid = (c1 + c2) / 2, t = 0.12, fw = 0.17;
  const add = (m) => m && g.add(m);
  const rect = (u1, y1, u2, y2, d1, d2, mat) =>
    w.axis === 'x' ? box(u1, y1, d1, u2, y2, d2, mat) : box(d1, y1, u1, d2, y2, u2, mat);
  add(rect(a, ys, b, ys + fw, mid - t, mid + t, M.frame));
  add(rect(a, yh - fw, b, yh, mid - t, mid + t, M.frame));
  add(rect(a, ys, a + fw, yh, mid - t, mid + t, M.frame));
  add(rect(b - fw, ys, b, yh, mid - t, mid + t, M.frame));
  const n = Math.max(1, Math.round((b - a) / 3));
  for (let i = 1; i < n; i++) { const u = a + ((b - a) * i) / n; add(rect(u - fw / 2, ys, u + fw / 2, yh, mid - t, mid + t, M.frame)); }
  const glass = rect(a + fw, ys + fw, b - fw, yh - fw, mid - 0.02, mid + 0.02, M.glass);
  if (glass) { glass.castShadow = false; g.add(glass); }
  // sill outside and inside
  add(rect(a - 0.1, ys - 0.08, b + 0.1, ys, c1 - 0.12, c2 + 0.12, M.granite));
  return g;
}

// hinged teak door leaf, slightly open, in a teak frame
function doorUnit(o, y0, head, M, main) {
  const g = new THREE.Group(); g.name = 'door';
  const [c1, c2] = o.band, mid = (c1 + c2) / 2, w = o.b - o.a;
  const frame = 0.25, lt = 0.13;
  const rect = (u1, y1, u2, y2, d1, d2, mat) =>
    o.axis === 'x' ? box(u1, y1, d1, u2, y2, d2, mat) : box(d1, y1, u1, d2, y2, u2, mat);
  g.add(rect(o.a, y0, o.a + frame, head, c1 - 0.02, c2 + 0.02, M.teak));
  g.add(rect(o.b - frame, y0, o.b, head, c1 - 0.02, c2 + 0.02, M.teak));
  g.add(rect(o.a, head - frame, o.b, head, c1 - 0.02, c2 + 0.02, M.teak));
  const leaves = main ? 2 : 1;
  const lw = (w - 2 * frame) / leaves;
  for (let i = 0; i < leaves; i++) {
    const hinge = i === 0 ? o.a + frame : o.b - frame;
    const dir = i === 0 ? 1 : -1;
    const leaf = new THREE.Group();
    const m = o.axis === 'x' ? box(0, 0, -lt / 2, lw * dir, head - frame - y0, lt / 2, M.teak)
      : box(-lt / 2, 0, 0, lt / 2, head - frame - y0, lw * dir, M.teak);
    if (!m) continue;
    if (dir < 0) { m.geometry.computeBoundingBox(); }
    leaf.add(m);
    leaf.position.set(o.axis === 'x' ? hinge : mid, y0, o.axis === 'x' ? mid : hinge);
    leaf.rotation.y = (main ? 0.25 : 0.6) * dir * (o.axis === 'x' ? -1 : 1);
    leaf.userData.door = { closed: 0, open: leaf.rotation.y };
    g.add(leaf);
  }
  return g;
}

// sliding glass door: two panels in black frames
function slidingDoor(o, y0, head, M) {
  const g = new THREE.Group();
  const [c1, c2] = o.band, mid = (c1 + c2) / 2, w = o.b - o.a;
  const rect = (u1, y1, u2, y2, d1, d2, mat) =>
    o.axis === 'x' ? box(u1, y1, d1, u2, y2, d2, mat) : box(d1, y1, u1, d2, y2, u2, mat);
  const fw = 0.15;
  for (const [u1, u2, off] of [[o.a, o.a + w * 0.55, -0.07], [o.a + w * 0.45, o.b, 0.07]]) {
    g.add(rect(u1, y0, u2, y0 + fw, mid + off - 0.05, mid + off + 0.05, M.frame));
    g.add(rect(u1, head - fw, u2, head, mid + off - 0.05, mid + off + 0.05, M.frame));
    g.add(rect(u1, y0, u1 + fw, head, mid + off - 0.05, mid + off + 0.05, M.frame));
    g.add(rect(u2 - fw, y0, u2, head, mid + off - 0.05, mid + off + 0.05, M.frame));
    const gl = rect(u1 + fw, y0 + fw, u2 - fw, head - fw, mid + off - 0.015, mid + off + 0.015, M.glass);
    gl.castShadow = false; g.add(gl);
  }
  return g;
}

// a glass wall along one of the drawing's single lines; sliders get a door-height transom
function glassWall(gw, y0, y1, M, doorHead) {
  const g = new THREE.Group();
  const [x1, z1, x2, z2] = gw.line;
  const alongX = Math.abs(z1 - z2) < 1e-6;
  const a = alongX ? Math.min(x1, x2) : Math.min(z1, z2), b = alongX ? Math.max(x1, x2) : Math.max(z1, z2);
  const c = alongX ? z1 : x1;
  const rect = (u1, ya, u2, yb, d1, d2, mat) => alongX ? box(u1, ya, d1, u2, yb, d2, mat) : box(d1, ya, u1, d2, yb, u2, mat);
  const head = gw.kind === 'slider' ? y0 + doorHead : y1;
  if (gw.kind === 'slider') g.add(rect(a, head, b, y1, c - 0.19, c + 0.19, M.paint));
  const n = Math.max(2, Math.round((b - a) / 3.5));
  for (let i = 0; i <= n; i++) { const u = a + ((b - a) * i) / n; g.add(rect(u - 0.08, y0, u + 0.08, head, c - 0.1, c + 0.1, M.frame)); }
  g.add(rect(a, y0, b, y0 + 0.15, c - 0.1, c + 0.1, M.frame));
  g.add(rect(a, head - 0.15, b, head, c - 0.1, c + 0.1, M.frame));
  const gl = rect(a, y0 + 0.15, b, head - 0.15, c - 0.02, c + 0.02, M.glass);
  gl.castShadow = false; g.add(gl);
  return g;
}

// glass railing: steel posts, glass panel, steel top rail (3'-6")
function railing(r, y0, M) {
  const g = new THREE.Group();
  const [x1, z1, x2, z2] = r;
  const alongX = Math.abs(z1 - z2) < 1e-6;
  const a = alongX ? Math.min(x1, x2) : Math.min(z1, z2), b = alongX ? Math.max(x1, x2) : Math.max(z1, z2);
  const c = alongX ? z1 : x1;
  const rect = (u1, ya, u2, yb, d1, d2, mat) => alongX ? box(u1, ya, d1, u2, yb, d2, mat) : box(d1, ya, u1, d2, yb, u2, mat);
  const h = 3.5;
  g.add(rect(a, y0 + h - 0.12, b, y0 + h, c - 0.09, c + 0.09, M.steel));
  const n = Math.max(1, Math.round((b - a) / 4));
  for (let i = 0; i <= n; i++) { const u = a + ((b - a) * i) / n; g.add(rect(u - 0.06, y0, u + 0.06, y0 + h, c - 0.06, c + 0.06, M.steel)); }
  const gl = rect(a, y0 + 0.15, b, y0 + h - 0.12, c - 0.02, c + 0.02, M.glass);
  gl.castShadow = false; g.add(gl);
  return g;
}

// parapet along a roof ring's edges, inside the edge, with a dark coping
function parapet(group, ring, y0, y1, M) {
  const t = 0.375;
  // ring area sign tells which side is inside
  let area = 0;
  for (let i = 0; i < ring.length; i++) { const p = ring[i], q = ring[(i + 1) % ring.length]; area += p[0] * q[1] - q[0] * p[1]; }
  for (let i = 0; i < ring.length; i++) {
    const p = ring[i], q = ring[(i + 1) % ring.length];
    const dx = q[0] - p[0], dz = q[1] - p[1], len = Math.hypot(dx, dz);
    if (len < 0.3) continue;
    // inward normal
    let nx = -dz / len, nz = dx / len;
    if (area < 0) { nx = -nx; nz = -nz; }
    const xs = [p[0], q[0], p[0] + nx * t, q[0] + nx * t], zs = [p[1], q[1], p[1] + nz * t, q[1] + nz * t];
    group.add(box(Math.min(...xs), y0, Math.min(...zs), Math.max(...xs), y1, Math.max(...zs), M.paint));
    const cx = [p[0] - nx * 0.08, q[0] - nx * 0.08, p[0] + nx * (t + 0.08), q[0] + nx * (t + 0.08)];
    const cz = [p[1] - nz * 0.08, q[1] - nz * 0.08, p[1] + nz * (t + 0.08), q[1] + nz * (t + 0.08)];
    group.add(box(Math.min(...cx), y1, Math.min(...cz), Math.max(...cx), y1 + 0.15, Math.max(...cz), M.coping));
  }
}

// U-shaped stair from the drawing: flight up along -z in x_up, landing at the rear, flight back along +z in x_down
export function stairHeights(plan) {
  const s = plan.stair, n = s.risers[0] + s.risers[1];
  return { riser: plan.floor_to_floor / n, n };
}

function stair(group, plan, y0, M) {
  const s = plan.stair, { riser } = stairHeights(plan);
  const [n1, n2] = s.risers;
  const t = s.tread;
  // flight 1: nosings at z = first_nosing_z - k t (k = 0 .. n1 - 2); the last riser lands on the landing
  for (let k = 0; k < n1 - 1; k++) {
    const zf = s.first_nosing_z - k * t;
    const zb = k === n1 - 2 ? s.landing[3] : zf - t;
    group.add(box(s.x_up[0], y0, zb, s.x_up[1], y0 + (k + 1) * riser, zf, [M.paint, M.paint, M.granite, M.ceiling, M.granite, M.paint]));
  }
  const yl = y0 + n1 * riser;
  group.add(box(s.landing[0], yl - 0.5, s.landing[1], s.landing[2], yl, s.landing[3], [M.paint, M.paint, M.granite, M.ceiling, M.paint, M.paint]));
  // flight 2: nosings at z = landing edge + t .. down_last_nosing_z
  for (let k = 0; k < n2 - 1; k++) {
    const zb = s.landing[3] + k * t + (s.down_last_nosing_z - s.landing[3] - (n2 - 2) * t);
    const zf = zb + t;
    const zs = k === 0 ? s.landing[3] : zb;
    group.add(box(s.x_down[0], yl + k * riser, zs, s.x_down[1], yl + (k + 1) * riser, zf,
      [M.paint, M.paint, M.granite, M.ceiling, M.granite, M.paint]));
  }
  // inner handrails along the well: a steel rail on posts, 3 ft above the nosings
  for (const x of [s.well[0], s.well[1]]) {
    const up = x === s.well[0];
    const za = up ? s.first_nosing_z : s.landing[3], zb = up ? s.landing[3] : s.down_last_nosing_z + t;
    const ya = up ? y0 + riser : yl, yb = up ? yl : y0 + plan.floor_to_floor;
    group.add(bar([x, ya + 3, za], [x, yb + 3, zb], 0.06, M.steel));
    const posts = 6;
    for (let i = 0; i <= posts; i++) {
      const f = i / posts, z = za + (zb - za) * f, y = ya + (yb - ya) * f;
      group.add(box(x - 0.035, y, z - 0.035, x + 0.035, y + 3, z + 0.035, M.steel));
    }
  }
}

// a round bar between two points
export function bar(a, b, r, mat) {
  const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b);
  const len = A.distanceTo(B);
  const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, len, 10), mat);
  m.position.copy(A).add(B).multiplyScalar(0.5);
  m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), B.clone().sub(A).normalize());
  m.castShadow = true;
  return m;
}

function stairRoom(group, plan, M) {
  const [x1, z1, x2, z2] = plan.stair_room, y0 = plan.levels.roof, y1 = y0 + 9;
  const t = 0.375;
  const S = [M.stone, M.stone, M.coping, M.ceiling, M.stone, M.stone];
  group.add(box(x1, y0, z1, x1 + t, y1, z2, S));
  group.add(box(x2 - t, y0, z1, x2, y1, z2, S));
  group.add(box(x1, y0, z1, x2, y1, z1 + t, S));
  // front wall with a door to the terrace
  group.add(box(x1, y0, z2 - t, 29.5, y1, z2, S));
  group.add(box(33.0, y0, z2 - t, x2, y1, z2, S));
  group.add(box(29.5, y0 + 8, z2 - t, 33.0, y1, z2, S));
  group.add(box(x1 - 0.3, y1, z1 - 0.3, x2 + 0.3, y1 + 0.6, z2 + 0.3, [M.paint, M.paint, M.concrete, M.ceiling, M.paint, M.paint]));
  // the stair well floor on the roof: landing slab around the arriving flight
  group.add(box(25.5, y0 - plan.slab, 16.42, 34.0, y0, z2 - t, [M.paint, M.paint, M.granite, M.ceiling, M.paint, M.paint]));
}
