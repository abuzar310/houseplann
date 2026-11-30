// Built-in things the drawing shows: wardrobes, the seat steps, the pool, the entrance steps, the pebble court,
// the indoor garden and the front planter ledge.
import * as THREE from 'three';
import { box } from './geom.js';

export function buildFixtures(plan, M, floors) {
  const L = plan.levels;
  for (const k of ['gf', 'ff']) {
    const y0 = L[k];
    for (const f of plan.floors[k].fixtures) {
      const g = floors[k];
      if (f.kind === 'closet') g.add(closet(f.r, y0, M));
      if (f.kind === 'seats') for (const t of f.tiers) for (const p of t.parts) {
        g.add(box(p[0], y0, p[1], p[2], y0 + t.h, p[3], [M.woodWarm, M.woodWarm, M.woodWarm, M.ceiling, M.woodWarm, M.woodWarm]));
      }
      if (f.kind === 'pool') pool(g, f.r, M);
      if (f.kind === 'steps') steps(g, f.r, L.gf, f.n, M);
      if (f.kind === 'court') court(g, f.r, M);
      if (f.kind === 'garden') garden(g, f.r, y0, M);
      if (f.kind === 'planter') planter(g, f.r, y0, M);
    }
  }
}

function closet(r, y0, M) {
  const g = new THREE.Group();
  const [x1, z1, x2, z2] = r;
  const h = 8.0;
  g.add(box(x1, y0, z1, x2, y0 + h, z2, M.teak));
  // shutters: vertical grooves facing the room (the closets' open side is +z for these)
  const n = Math.max(2, Math.round((z2 - z1) / 1.7));
  for (let i = 1; i < n; i++) {
    const z = z1 + ((z2 - z1) * i) / n;
    g.add(box(x1 - 0.01, y0 + 0.3, z - 0.02, x2 + 0.01, y0 + h - 0.3, z + 0.02, M.black));
  }
  return g;
}

function pool(g, r, M) {
  const [x1, z1, x2, z2] = r;
  const top = 1.5, water = 1.2, bottom = -3.5;
  const t = 0.4;
  // tank walls (tiled inside) and floor
  g.add(box(x1, bottom, z1, x2, bottom + 0.3, z2, M.poolTile));
  g.add(box(x1, bottom, z1, x1 + t, top, z2, M.poolTile));
  g.add(box(x2 - t, bottom, z1, x2, top, z2, M.poolTile));
  g.add(box(x1, bottom, z1, x2, top, z1 + t, M.poolTile));
  g.add(box(x1, bottom, z2 - t, x2, top, z2, M.poolTile));
  // coping
  const C = [M.granite, M.granite, M.granite, M.granite, M.granite, M.granite];
  g.add(box(x1 - 0.2, top, z1, x2 + 0.2, top + 0.12, z1 + t + 0.4, C));
  g.add(box(x1 - 0.2, top, z2 - t - 0.4, x2 + 0.2, top + 0.12, z2 + 0.2, C));
  g.add(box(x1 - 0.2, top, z1, x1 + t + 0.4, top + 0.12, z2, C));
  g.add(box(x2 - t - 0.4, top, z1, x2 + 0.2, top + 0.12, z2, C));
  const w = new THREE.Mesh(new THREE.PlaneGeometry(x2 - x1 - 2 * t, z2 - z1 - 2 * t), M.water);
  w.rotation.x = -Math.PI / 2;
  w.position.set((x1 + x2) / 2, water, (z1 + z2) / 2);
  w.receiveShadow = true;
  w.name = 'water';
  // world-space UVs for the ripple normal map
  const uv = w.geometry.attributes.uv;
  for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * (x2 - x1), uv.getY(i) * (z2 - z1));
  g.add(w);
  // the deck and the corridor beside the pool sit on a raised base
  g.add(box(x1, 0, z2, x2 + 3.0, top - 0.02, z2 + 1.0, [M.plinth, M.plinth, M.deck, M.plinth, M.plinth, M.plinth]));
}

function steps(g, r, top, n, M) {
  const [x1, z1, x2, z2] = r;
  const d = (z2 - z1) / n, h = top / (n + 1);
  for (let i = 0; i < n; i++) {
    const za = z1 + i * d;
    g.add(box(x1, 0, za, x2, top - (i + 1) * h, z2, [M.granite, M.granite, M.granite, M.granite, M.granite, M.granite]));
  }
}

function court(g, r, M) {
  const [x1, z1, x2, z2] = r;
  // a frangipani-like small tree and stepping stones on the pebbles
  for (let i = 0; i < 4; i++) g.add(box(x1 + 1.2 + i * 2.2, 1.0, z1 + 2.0, x1 + 2.6 + i * 2.2, 1.12, z1 + 3.2, M.granite));
  g.add(plant(x2 - 1.8, 1.0, z2 - 1.8, 1.5, 6.5, M));
}

function garden(g, r, y0, M) {
  const [x1, z1, x2, z2] = r;
  g.add(box(x1 + 0.2, y0, z1 + 0.2, x2 - 0.2, y0 + 0.6, z2 - 0.2, [M.stone, M.stone, M.soil, M.stone, M.stone, M.stone]));
  for (const [fx, fz, s, h] of [[0.25, 0.4, 1.2, 4.5], [0.55, 0.65, 1.0, 7], [0.8, 0.35, 1.3, 5.5], [0.4, 0.75, 0.8, 3]]) {
    g.add(plant(x1 + (x2 - x1) * fx, y0 + 0.6, z1 + (z2 - z1) * fz, s, h, M));
  }
}

function planter(g, r, y0, M) {
  const [x1, z1, x2, z2] = r;
  const S = [M.teakClad, M.teakClad, M.soil, M.ceiling, M.teakClad, M.teakClad];
  g.add(box(x1, y0 - 0.5, z1, x2, y0 + 2.0, z2, S));
  for (let x = x1 + 1.2; x < x2 - 0.8; x += 1.9) g.add(plant(x, y0 + 2.0, (z1 + z2) / 2, 0.9, 2.2, M));
}

// a simple leafy plant: a few leaf clusters on a stem
export function plant(x, y, z, spread, height, M) {
  const g = new THREE.Group();
  const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.09, height * 0.6, 6), M.pot);
  stem.position.set(x, y + height * 0.3, z); g.add(stem);
  const geo = new THREE.IcosahedronGeometry(1, 1);
  const n = 5;
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2 + spread;
    const r = spread * 0.45;
    const m = new THREE.Mesh(geo, M.leaf);
    m.scale.set(spread * 0.55, spread * 0.38, spread * 0.55);
    m.position.set(x + Math.cos(a) * r, y + height * (0.62 + 0.25 * ((i % 3) / 2)), z + Math.sin(a) * r);
    g.add(m);
  }
  g.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  return g;
}
