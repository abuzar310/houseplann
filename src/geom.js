// Geometry helpers. 1 unit = 1 ft, Y up; plan X -> x, plan Z -> z.
import * as THREE from 'three';

// An axis-aligned box with world-space UVs (feet) and one material group per face, in the order
// +x, -x, +y, -y, +z, -z (the same as BoxGeometry). mats: one material or an array of 6.
export function worldBoxGeometry(x1, y1, z1, x2, y2, z2) {
  const pos = [], nor = [], uv = [], idx = [];
  const groups = [];
  const face = (n, corners, uvOf) => {
    const start = pos.length / 3;
    for (const c of corners) { pos.push(...c); nor.push(...n); uv.push(...uvOf(c)); }
    idx.push(start, start + 1, start + 2, start, start + 2, start + 3);
    groups.push(idx.length - 6);
  };
  // corners listed counter-clockwise seen from outside
  face([1, 0, 0], [[x2, y1, z2], [x2, y1, z1], [x2, y2, z1], [x2, y2, z2]], (c) => [-c[2], c[1]]);
  face([-1, 0, 0], [[x1, y1, z1], [x1, y1, z2], [x1, y2, z2], [x1, y2, z1]], (c) => [c[2], c[1]]);
  face([0, 1, 0], [[x1, y2, z2], [x2, y2, z2], [x2, y2, z1], [x1, y2, z1]], (c) => [c[0], -c[2]]);
  face([0, -1, 0], [[x1, y1, z1], [x2, y1, z1], [x2, y1, z2], [x1, y1, z2]], (c) => [c[0], c[2]]);
  face([0, 0, 1], [[x1, y1, z2], [x2, y1, z2], [x2, y2, z2], [x1, y2, z2]], (c) => [c[0], c[1]]);
  face([0, 0, -1], [[x2, y1, z1], [x1, y1, z1], [x1, y2, z1], [x2, y2, z1]], (c) => [-c[0], c[1]]);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  groups.forEach((s, i) => g.addGroup(s, 6, i));
  return g;
}

export function box(x1, y1, z1, x2, y2, z2, mats) {
  if (x2 - x1 < 1e-4 || y2 - y1 < 1e-4 || z2 - z1 < 1e-4) return null;
  const m = new THREE.Mesh(worldBoxGeometry(x1, y1, z1, x2, y2, z2), mats);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}

// A horizontal slab from a plan polygon (with holes), from y0 to y1. Groups: 0 = top, 1 = bottom, 2 = sides.
// UVs: top/bottom = plan coordinates in feet; sides = distance along the edge and height.
export function slabGeometry(outer, holes, y0, y1) {
  const shape = new THREE.Shape(outer.map(([x, z]) => new THREE.Vector2(x, z)));
  for (const h of holes || []) shape.holes.push(new THREE.Path(h.map(([x, z]) => new THREE.Vector2(x, z))));
  const { shape: contour, holes: holePts } = shape.extractPoints(1);
  const tris = THREE.ShapeUtils.triangulateShape(contour, holePts);
  const all = contour.concat(...holePts);
  const pos = [], nor = [], uv = [], idx = [], groups = [];
  // normal.y of triangle (a, b, c) in the XZ plane: (b - a) x (c - a), y component
  const ny = (a, b, c) => (b.y - a.y) * (c.x - a.x) - (b.x - a.x) * (c.y - a.y);
  const cap = (y, up) => {
    const base = pos.length / 3, s = idx.length;
    for (const p of all) { pos.push(p.x, y, p.y); nor.push(0, up ? 1 : -1, 0); uv.push(p.x, up ? -p.y : p.y); }
    for (const [a, b, c] of tris) {
      const n = ny(all[a], all[b], all[c]);
      if ((n > 0) === up) idx.push(base + a, base + b, base + c); else idx.push(base + a, base + c, base + b);
    }
    groups.push([s, idx.length - s]);
  };
  cap(y1, true);
  cap(y0, false);
  const inside = (x, z) => pointInPoly(x, z, contour.map((p) => [p.x, p.y])) &&
    !holePts.some((h) => pointInPoly(x, z, h.map((p) => [p.x, p.y])));
  const s2 = idx.length;
  for (const r of [contour, ...holePts]) {
    let along = 0;
    for (let i = 0; i < r.length; i++) {
      const p = r[i], q = r[(i + 1) % r.length];
      const dx = q.x - p.x, dz = q.y - p.y, len = Math.hypot(dx, dz);
      if (len < 1e-6) continue;
      let nx = dz / len, nz = -dx / len;
      const mx = (p.x + q.x) / 2, mz = (p.y + q.y) / 2;
      if (inside(mx + nx * 0.01, mz + nz * 0.01)) { nx = -nx; nz = -nz; }
      const b = pos.length / 3;
      pos.push(p.x, y0, p.y, q.x, y0, q.y, q.x, y1, q.y, p.x, y1, p.y);
      for (let k = 0; k < 4; k++) nor.push(nx, 0, nz);
      uv.push(along, y0, along + len, y0, along + len, y1, along, y1);
      along += len;
      // triangle (v0, v1, v2): its normal is (v1 - v0) x (v2 - v0) = (dx, 0, dz) x (dx, h, dz)
      const h = y1 - y0;
      const cx = 0 * dz - dz * h, cz = dx * h - 0 * dx;   // x and z components of the cross product
      if (cx * nx + cz * nz > 0) idx.push(b, b + 1, b + 2, b, b + 2, b + 3); else idx.push(b, b + 2, b + 1, b, b + 3, b + 2);
    }
  }
  groups.push([s2, idx.length - s2]);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  groups.forEach(([s, c], i) => g.addGroup(s, c, i));
  return g;
}

export function slab(outer, holes, y0, y1, mats) {
  const m = new THREE.Mesh(slabGeometry(outer, holes, y0, y1), mats);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}

export function pointInPoly(x, z, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, zi] = poly[i], [xj, zj] = poly[j];
    if ((zi > z) !== (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  return inside;
}

export const inRect = (x, z, r, pad = 0) => x >= r[0] - pad && x <= r[2] + pad && z >= r[1] - pad && z <= r[3] + pad;
