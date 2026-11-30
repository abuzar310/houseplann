// Walk through the house at eye height: drag to look, W A S D / arrows (or the on-screen pad) to move.
// Walls stop you, the stair takes you between floors, and you cannot step into the open-to-below areas.
import * as THREE from 'three';
import { inRect } from './geom.js';
import { stairHeights, GF_ROOM_LEVEL } from './structure.js';
import { pointInPoly } from './geom.js';

const EYE = 5.3, RADIUS = 0.8, SPEED = 7;

export function createWalk(camera, dom, plan, colliders) {
  const L = plan.levels, s = plan.stair, { riser } = stairHeights(plan);
  const [n1] = s.risers;
  let active = false, yaw = 0, pitch = 0, footY = L.gf;
  const pos = new THREE.Vector3();
  const keys = new Set();
  const pad = { x: 0, y: 0 };

  // height of the stair at (x, z) for the flight starting on a floor at y0, or null if not on it
  const stairY = (x, z, y0) => {
    const yl = y0 + n1 * riser;
    const zStart = s.first_nosing_z + s.tread;
    if (x >= s.x_up[0] && x <= s.x_up[1] && z <= zStart && z >= s.landing[3]) return y0 + (n1 * riser * (zStart - z)) / (zStart - s.landing[3]);
    if (z >= s.landing[1] && z <= s.landing[3] && x >= s.landing[0] && x <= s.landing[2]) return yl;
    const zEnd = s.down_last_nosing_z + s.tread;
    if (x >= s.x_down[0] && x <= s.x_down[1] && z >= s.landing[3] && z <= zEnd) return yl + ((y0 + plan.floor_to_floor - yl) * (z - s.landing[3])) / (zEnd - s.landing[3]);
    return null;
  };
  const storeyOf = (y) => (y > L.roof - 1.5 ? 'roof' : y > L.ff - 1 ? 'ff' : 'gf');
  const pool = plan.floors.gf.fixtures.find((f) => f.kind === 'pool')?.r;
  const roofRings = plan.slabs.roof.map((r) => r.outer);
  const [sx1, sz1, sx2, sz2] = plan.stair_room;
  // floor height where you stand when not on the stair
  const floorAt = (x, z, k) => {
    if (k === 'roof') return L.roof;
    if (k === 'ff') return L.ff;
    const room = plan.floors.gf.rooms.find((r) => pointInPoly(x, z, r.poly));
    return room ? (GF_ROOM_LEVEL[room.name] ?? L.gf) : L.gf;
  };
  const onStair = (x, z) => x >= s.x_up[0] && x <= s.x_down[1] && z >= s.landing[1] && z <= s.first_nosing_z + s.tread;
  const blocked = (x, z, y) => {
    const k = storeyOf(y + 0.5);
    if (x < 0.5 || x > 63.5 || z < 2.9 || z > 39.5) return true;
    if (k === 'gf' && pool && inRect(x, z, pool, 0.3)) return true;
    if (k === 'roof') {
      // the terrace: inside the roof outline, out of the stair room only through its door
      if (!roofRings.some((r) => pointInPoly(x, z, r))) return true;
      const inRoom = (px, pz) => px > sx1 && px < sx2 && pz > sz1 && pz < sz2;
      if (inRoom(pos.x, pos.z) !== inRoom(x, z) && !(x > 29.7 && x < 32.8)) return true;
      return false;
    }
    if (colliders[k].some((r) => inRect(x, z, r, RADIUS * 0.6))) return true;
    if (k === 'ff') {
      for (const v of plan.floors.ff.voids) {
        if (v.name === 'Stair') continue;
        if (inRect(x, z, v.r, -0.1)) return true;
      }
    }
    // the stair well between the flights
    if (x > s.well[0] + 0.2 && x < s.well[1] - 0.2 && z > s.landing[3] + 0.3 && z < 17.5) return true;
    return false;
  };

  const look = { on: false, x: 0, y: 0 };
  dom.addEventListener('pointerdown', (e) => { if (!active) return; look.on = true; look.x = e.clientX; look.y = e.clientY; });
  addEventListener('pointerup', () => { look.on = false; });
  addEventListener('pointermove', (e) => {
    if (!active || !look.on) return;
    yaw -= (e.clientX - look.x) * 0.004; pitch -= (e.clientY - look.y) * 0.004;
    pitch = Math.max(-1.2, Math.min(1.2, pitch));
    look.x = e.clientX; look.y = e.clientY;
  });
  addEventListener('keydown', (e) => keys.add(e.key.toLowerCase()));
  addEventListener('keyup', (e) => keys.delete(e.key.toLowerCase()));

  const padEl = document.getElementById('pad'), stick = document.getElementById('stick');
  const padMove = (e) => {
    const r = padEl.getBoundingClientRect();
    const dx = (e.clientX - (r.left + r.width / 2)) / (r.width / 2), dy = (e.clientY - (r.top + r.height / 2)) / (r.height / 2);
    const l = Math.min(1, Math.hypot(dx, dy)) / (Math.hypot(dx, dy) || 1);
    pad.x = dx * l; pad.y = dy * l;
    stick.style.transform = `translate(${pad.x * 40}px, ${pad.y * 40}px)`;
  };
  padEl.addEventListener('pointerdown', (e) => { e.stopPropagation(); padEl.setPointerCapture(e.pointerId); padMove(e); });
  padEl.addEventListener('pointermove', (e) => { if (padEl.hasPointerCapture(e.pointerId)) padMove(e); });
  padEl.addEventListener('pointerup', () => { pad.x = pad.y = 0; stick.style.transform = ''; });

  return {
    enter(k) {
      active = true;
      footY = L[k];
      // start in the foyer facing into the living room (ground) or on the walkway (first floor)
      if (k === 'gf') { pos.set(47, 0, 28); yaw = Math.PI / 2 + 0.25; } else { pos.set(34.1, 0, 22); yaw = Math.PI; }
      pitch = -0.05;
      camera.fov = 70; camera.updateProjectionMatrix();
    },
    exit() { active = false; camera.position.set(98, 62, 92); dispatchEvent(new Event('resize')); },
    update(dt) {
      const f = (keys.has('w') || keys.has('arrowup') ? 1 : 0) - (keys.has('s') || keys.has('arrowdown') ? 1 : 0) - pad.y;
      const r = (keys.has('d') || keys.has('arrowright') ? 1 : 0) - (keys.has('a') || keys.has('arrowleft') ? 1 : 0) + pad.x;
      const fw = new THREE.Vector3(-Math.sin(yaw), 0, -Math.cos(yaw)), rt = new THREE.Vector3(Math.cos(yaw), 0, -Math.sin(yaw));
      const mv = fw.multiplyScalar(f).add(rt.multiplyScalar(r));
      if (mv.lengthSq() > 1) mv.normalize();
      mv.multiplyScalar(SPEED * dt);
      for (const [dx, dz] of [[mv.x, 0], [0, mv.z]]) {
        const nx = pos.x + dx, nz = pos.z + dz;
        if (!blocked(nx, nz, footY)) { pos.x = nx; pos.z = nz; }
      }
      // floor height: on the stair, the flight nearest your height (ground->first or first->roof); elsewhere
      // the floor of the storey you are on
      let y = null;
      if (onStair(pos.x, pos.z)) {
        const cands = [stairY(pos.x, pos.z, L.gf), stairY(pos.x, pos.z, L.ff)].filter((v) => v != null);
        if (cands.length) y = cands.reduce((a, b) => (Math.abs(a - footY) <= Math.abs(b - footY) ? a : b));
        if (y != null && Math.abs(y - footY) > 2.5) y = null;
      }
      if (y == null) y = floorAt(pos.x, pos.z, storeyOf(footY + 0.5));
      footY += (y - footY) * Math.min(1, dt * 12);
      camera.position.set(pos.x, footY + EYE, pos.z);
      camera.rotation.set(pitch, yaw, 0, 'YXZ');
    },
    get active() { return active; },
    get state() { return { x: pos.x, z: pos.z, footY }; },
    set(x, z, foot, yw) { pos.set(x, 0, z); footY = foot; if (yw != null) yaw = yw; },
    keys,
  };
}
