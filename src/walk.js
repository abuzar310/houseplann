// Walk through the house at eye height.
//   Computer: the mouse looks around (it is captured, as in a game: Esc frees it, a click takes it back),
//             W A S D or the arrows move, Shift runs, Space jumps, C crouches, a click walks to the spot you look at,
//             1 and 2 go to the ground and the first floor, [ and ] make the mouse slower or faster.
//             With the mouse free you can still drag to look, and use the map and the buttons.
//   Phone:    left thumb to move, drag to look, tap the floor to walk there.
//   Both:     tap a room on the map to jump there; the stair takes you between floors.
// Walls stop you, and you cannot step into the open-to-below areas.
import * as THREE from 'three';
import { inRect, pointInPoly } from './geom.js';
import { stairHeights, GF_ROOM_LEVEL } from './structure.js';

const EYE = 5.3, CROUCH = 3.5, RADIUS = 0.8;      // feet
const SPEED = 8.5, RUN = 1.75;                     // ft/s, and how much faster with Shift
const JUMP = 1.9, GRAVITY = 44;                    // jump height (ft: the eye stays under an 8 ft door head), ft/s²
const STEP = 1 / 50;                               // longest movement step (s): a slow frame is walked in several
const LOOK = 0.0022;                               // radians per mouse count with the mouse captured
const FLOOR_NAME = { gf: 'Ground floor', ff: 'First floor', roof: 'Terrace' };
const OUTSIDE = /yard|parking|sit-out|balcony|porch|pool|court|garden|utility/i;

export function createWalk(camera, dom, plan, colliders, { scene, onExit } = {}) {
  const L = plan.levels, s = plan.stair, { riser } = stairHeights(plan);
  const [n1] = s.risers;
  const [PW, PD] = plan.plot;
  let active = false, yaw = 0, pitch = 0, footY = L.gf;
  let air = 0, vy = 0, eye = EYE;           // height above the floor in a jump and its speed; the eye height now
  let jump = false;                         // Space was pressed since the last frame (a quick tap must not be lost)
  const pos = new THREE.Vector3();
  const vel = new THREE.Vector2();          // smoothed ground speed (x, z), ft/s
  const keys = new Set();
  const pad = { x: 0, y: 0 };
  let goal = null;                          // where a tap on the floor is taking you: { x, z, stuck, last }

  // ---------------------------------------------------------------- where you can stand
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
  const roomAt = (x, z, k) => plan.floors[k]?.rooms.find((r) => pointInPoly(x, z, r.poly));
  // floor height where you stand when not on the stair
  const floorAt = (x, z, k) => {
    if (k === 'roof') return L.roof;
    if (k === 'ff') return L.ff;
    const room = roomAt(x, z, 'gf');
    return room ? (GF_ROOM_LEVEL[room.name] ?? L.gf) : L.gf;
  };
  const onStair = (x, z) => x >= s.x_up[0] && x <= s.x_down[1] && z >= s.landing[1] && z <= s.first_nosing_z + s.tread;
  const blocked = (x, z, y) => {
    const k = storeyOf(y + 0.5);
    if (x < 0.5 || x > PW - 0.5 || z < 2.9 || z > PD - 0.5) return true;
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

  // ---------------------------------------------------------------- the screen: exit, room name, map, help
  const $ = (id) => document.getElementById(id);
  const hud = $('walkhud'), roomEl = $('wroom'), mapEl = $('wmap'), helpEl = $('whelp'), padEl = $('pad'), stick = $('stick');
  const coarse = matchMedia('(pointer: coarse)').matches;
  let helpTimer = 0;
  const showHelp = (on) => {
    clearTimeout(helpTimer);
    helpEl.hidden = !on;
    if (on) helpTimer = setTimeout(() => { helpEl.hidden = true; }, 9000);
  };
  helpEl.innerHTML = coarse
    ? '<b>Left thumb</b> move<br><b>Drag</b> look around<br><b>Tap the floor</b> walk there<br><b>Map</b> jump to a room'
    : '<b>Mouse</b> look around · <b>Esc</b> frees the mouse, a click takes it back<br>'
      + '<b>W A S D</b> or arrows: move · <b>Shift</b> run · <b>Space</b> jump · <b>C</b> crouch<br>'
      + '<b>Click</b> walk to the spot you look at · <b>1</b> <b>2</b> ground or first floor<br>'
      + '<b>[</b> <b>]</b> slower or faster mouse · <b>Map</b> (mouse free) jump to a room';
  // a short line at the top: `hint` stays until it is changed, `say` shows for a moment
  const noteEl = $('wnote');
  let noteTimer = 0, standing = '';
  const note = (t) => { noteEl.textContent = t; noteEl.hidden = !t; };
  const hint = (t) => { standing = t; clearTimeout(noteTimer); note(t); };
  const say = (t) => { clearTimeout(noteTimer); note(t); noteTimer = setTimeout(() => note(standing), 1600); };
  $('wexit').addEventListener('click', () => onExit?.());
  // a button that keeps the focus would be pressed again by Space
  hud.addEventListener('click', (e) => e.target.closest('button')?.blur());
  $('whelpbtn').addEventListener('click', () => showHelp(helpEl.hidden));
  hud.querySelectorAll('[data-wfloor]').forEach((b) => b.addEventListener('click', () => go(b.dataset.wfloor)));
  const used = () => { if (!helpEl.hidden) showHelp(false); };

  // the map: the plan of the floor you are on, a dot for you, a wedge for where you look
  const mctx = mapEl.getContext('2d');
  let mapKey = '';
  function drawMap() {
    const k = storeyOf(footY + 0.5), fk = k === 'roof' ? 'ff' : k;
    const key = `${fk}|${pos.x.toFixed(1)}|${pos.z.toFixed(1)}|${yaw.toFixed(2)}|${mapEl.clientWidth}`;
    if (key === mapKey) return;
    mapKey = key;
    const dpr = Math.min(devicePixelRatio || 1, 2), w = mapEl.clientWidth, h = mapEl.clientHeight;
    if (mapEl.width !== Math.round(w * dpr)) { mapEl.width = Math.round(w * dpr); mapEl.height = Math.round(h * dpr); }
    const g = mctx, sx = (w / PW) * dpr, sz = (h / PD) * dpr;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, mapEl.width, mapEl.height);
    g.lineJoin = 'round';
    for (const r of plan.floors[fk].rooms) {
      g.beginPath();
      r.poly.forEach(([x, z], i) => (i ? g.lineTo(x * sx, z * sz) : g.moveTo(x * sx, z * sz)));
      g.closePath();
      g.fillStyle = OUTSIDE.test(r.name) ? 'rgba(206, 214, 190, 0.95)' : 'rgba(250, 246, 238, 0.97)';
      g.fill();
      g.lineWidth = 1 * dpr; g.strokeStyle = 'rgba(70, 55, 40, 0.55)'; g.stroke();
    }
    if (fk === 'ff') {
      g.fillStyle = 'rgba(70, 55, 40, 0.16)';
      for (const v of plan.floors.ff.voids) if (/living|foyer/i.test(v.name)) g.fillRect(v.r[0] * sx, v.r[1] * sz, (v.r[2] - v.r[0]) * sx, (v.r[3] - v.r[1]) * sz);
    }
    // the stair
    g.strokeStyle = 'rgba(70, 55, 40, 0.45)'; g.lineWidth = 0.8 * dpr;
    for (let z = s.landing[3] + 0.8; z < s.first_nosing_z; z += 1.6) {
      g.beginPath(); g.moveTo(s.x_up[0] * sx, z * sz); g.lineTo(s.x_down[1] * sx, z * sz); g.stroke();
    }
    // you
    const px = pos.x * sx, pz = pos.z * sz, a = Math.atan2(-Math.cos(yaw), -Math.sin(yaw));
    g.beginPath(); g.moveTo(px, pz); g.arc(px, pz, 15 * dpr, a - 0.5, a + 0.5); g.closePath();
    g.fillStyle = 'rgba(138, 90, 43, 0.35)'; g.fill();
    g.beginPath(); g.arc(px, pz, 4 * dpr, 0, 7);
    g.fillStyle = '#8a5a2b'; g.fill(); g.lineWidth = 1.5 * dpr; g.strokeStyle = '#fff'; g.stroke();
  }
  mapEl.addEventListener('pointerdown', (e) => {
    e.stopPropagation(); used();
    const r = mapEl.getBoundingClientRect();
    const x = ((e.clientX - r.left) / r.width) * PW, z = ((e.clientY - r.top) / r.height) * PD;
    const k = storeyOf(footY + 0.5), fk = k === 'roof' ? 'ff' : k;
    const y = L[fk];
    let tx = x, tz = z;
    if (blocked(tx, tz, y)) {                                  // a wall or a void: use the room's middle
      const room = roomAt(x, z, fk); if (!room) return;
      [tx, tz] = room.label;
      if (blocked(tx, tz, y)) return;
    }
    const dx = tx - pos.x, dz = tz - pos.z;
    place(tx, tz, floorAt(tx, tz, fk));
    if (Math.hypot(dx, dz) > 3) yaw = Math.atan2(-dx, -dz);    // keep facing the way you travelled
  });

  let roomTimer = 0, roomText = '';
  function showRoom(dt) {
    roomTimer -= dt; if (roomTimer > 0) return; roomTimer = 0.2;
    const k = storeyOf(footY + 0.5);
    const name = onStair(pos.x, pos.z) && k !== 'roof' ? 'Staircase' : k === 'roof' ? '' : roomAt(pos.x, pos.z, k)?.name ?? '';
    const t = name ? `<b>${name}</b><span>${FLOOR_NAME[k]}</span>` : `<b>${FLOOR_NAME[k]}</b>`;
    if (t !== roomText) { roomText = t; roomEl.innerHTML = t; }
    hud.querySelectorAll('[data-wfloor]').forEach((b) => b.classList.toggle('on', b.dataset.wfloor === (k === 'roof' ? '' : k)));
  }

  // ---------------------------------------------------------------- looking and moving
  const clampPitch = () => { pitch = Math.max(-1.5, Math.min(1.5, pitch)); };
  // The mouse, captured as in a game (pointer lock): it turns the view without a button held and never reaches
  // the screen's edge. Esc frees it (the browser does that); a click on the view takes it back.
  const canLock = !coarse && !!dom.requestPointerLock;
  const locked = () => document.pointerLockElement === dom;
  // x, y: the click that asked, if one did. If the browser refuses, that click walks to its spot instead.
  function capture(x, y) {
    if (!canLock || locked()) return;
    const refused = () => { if (x != null && active && !locked()) walkTo(x, y); };
    try { dom.requestPointerLock()?.catch?.(refused); } catch { refused(); }
  }
  let sens = 1;                              // the mouse's speed, kept between visits
  const setSens = (v, tell) => {
    sens = Math.min(3, Math.max(0.3, v || 1));
    if (!tell) return;
    try { localStorage.setItem('walk-mouse', sens.toFixed(2)); } catch { /* no storage: it lasts for this visit */ }
    say(`Mouse speed ${Math.round(sens * 100)} %`);
  };
  try { setSens(parseFloat(localStorage.getItem('walk-mouse'))); } catch { /* no storage */ }
  const ptr = { move: null, look: null };
  const stickAt = (cx, cy, dx, dy) => {
    padEl.style.left = `${cx - 60}px`; padEl.style.top = `${cy - 60}px`; padEl.style.bottom = 'auto';
    stick.style.transform = `translate(${dx * 40}px, ${dy * 40}px)`;
    padEl.classList.add('held');
  };
  const stickRest = () => { padEl.style.left = padEl.style.top = padEl.style.bottom = ''; stick.style.transform = ''; padEl.classList.remove('held'); };
  dom.addEventListener('pointerdown', (e) => {
    if (!active) return;
    used();
    const touch = e.pointerType !== 'mouse';
    if (touch && !ptr.move && e.clientX < innerWidth * 0.45 && e.clientY > innerHeight * 0.4) {
      ptr.move = { id: e.pointerId, x0: e.clientX, y0: e.clientY };
      goal = null; marker.visible = false;
      stickAt(e.clientX, e.clientY, 0, 0);
    } else if (!ptr.look) {
      ptr.look = { id: e.pointerId, x: e.clientX, y: e.clientY, t: performance.now(), moved: 0 };
    } else return;
    try { dom.setPointerCapture(e.pointerId); } catch { /* a locked or synthetic pointer */ }
  });
  dom.addEventListener('pointermove', (e) => {
    if (!active) return;
    if (locked()) return;                    // the captured mouse is read below
    if (ptr.move && e.pointerId === ptr.move.id) {
      let dx = (e.clientX - ptr.move.x0) / 60, dy = (e.clientY - ptr.move.y0) / 60;
      const l = Math.hypot(dx, dy); if (l > 1) { dx /= l; dy /= l; }
      pad.x = dx; pad.y = dy;
      stickAt(ptr.move.x0, ptr.move.y0, dx, dy);
    } else if (ptr.look && e.pointerId === ptr.look.id) {
      const dx = e.clientX - ptr.look.x, dy = e.clientY - ptr.look.y;
      const k = e.pointerType === 'mouse' ? 0.004 : 0.005;
      yaw -= dx * k; pitch -= dy * k; clampPitch();
      ptr.look.x = e.clientX; ptr.look.y = e.clientY; ptr.look.moved += Math.abs(dx) + Math.abs(dy);
    }
  });
  const release = (e) => {
    if (ptr.move && e.pointerId === ptr.move.id) { ptr.move = null; pad.x = pad.y = 0; stickRest(); }
    if (ptr.look && e.pointerId === ptr.look.id) {
      const l = ptr.look; ptr.look = null;
      if (active && e.type === 'pointerup' && l.moved < 8 && performance.now() - l.t < 400) {
        // a click: with the mouse captured, walk to the spot in the middle of the view; with it free, capture it;
        // a tap on a phone walks to the spot tapped
        if (locked()) walkTo(innerWidth / 2, innerHeight / 2);
        else if (canLock && e.pointerType === 'mouse') capture(e.clientX, e.clientY);
        else walkTo(e.clientX, e.clientY);
      }
    }
  };
  dom.addEventListener('pointerup', release);
  dom.addEventListener('pointercancel', release);
  document.addEventListener('mousemove', (e) => {
    if (!active || !locked()) return;
    // a browser now and then reports one huge jump: each event is held to a turn a hand can make
    const mx = Math.max(-300, Math.min(300, e.movementX || 0)), my = Math.max(-300, Math.min(300, e.movementY || 0));
    yaw -= mx * LOOK * sens; pitch -= my * LOOK * sens; clampPitch();
    if (ptr.look) ptr.look.moved += Math.abs(mx) + Math.abs(my);
  });

  const freeLook = () => { if (locked()) document.exitPointerLock(); else capture(); };
  const showLock = () => {
    const on = locked();
    document.body.classList.toggle('freelook', on);
    $('wfree').textContent = on ? 'Esc: free the mouse' : 'Mouse look (F)';
    hint(active && canLock && !on ? 'Click the view to look around with the mouse' : '');
  };
  $('wfree').addEventListener('click', freeLook);
  document.addEventListener('pointerlockchange', showLock);
  addEventListener('keydown', (e) => {
    if (!active || e.target.closest?.('input, textarea')) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;            // a shortcut of the browser's, not a step
    const k = e.key.toLowerCase();
    if (k === 'f') { freeLook(); return; }
    if (k === '1' || k === '2') { go(k === '1' ? 'gf' : 'ff'); return; }
    if (k === '[' || k === ']') { setSens(sens * (k === ']' ? 1.15 : 1 / 1.15), true); return; }
    if (k.startsWith('arrow') || k === ' ') e.preventDefault();
    if (k === ' ' && !e.repeat) jump = true;
    keys.add(k); used();
  });
  addEventListener('keyup', (e) => {
    if (active && e.key === ' ') e.preventDefault();           // Space must not press a button that has the focus
    keys.delete(e.key.toLowerCase());
  });
  addEventListener('blur', () => keys.clear());

  // a ring on the floor where a tap is taking you
  const marker = new THREE.Mesh(new THREE.RingGeometry(0.42, 0.6, 40).rotateX(-Math.PI / 2),
    new THREE.MeshBasicMaterial({ color: 0x8a5a2b, transparent: true, opacity: 0.85, depthTest: false, toneMapped: false }));
  marker.renderOrder = 50; marker.visible = false; marker.name = 'walk marker';
  scene?.add(marker);
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
  function walkTo(cx, cy) {
    ndc.set((cx / innerWidth) * 2 - 1, -(cy / innerHeight) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const o = ray.ray.origin, d = ray.ray.direction;
    if (d.y > -0.04) return;                                   // a wall, the ceiling or the sky
    const t = (footY - o.y) / d.y;
    if (t <= 0 || t > 80) return;
    // go as far along the straight line as there is free floor
    const tx = o.x + d.x * t, tz = o.z + d.z * t, n = Math.ceil(Math.hypot(tx - pos.x, tz - pos.z) / 0.4);
    let gx = pos.x, gz = pos.z;
    for (let i = 1; i <= n; i++) {
      const x = pos.x + ((tx - pos.x) * i) / n, z = pos.z + ((tz - pos.z) * i) / n;
      if (blocked(x, z, footY) && !onStair(x, z)) break;
      gx = x; gz = z;
    }
    if (Math.hypot(gx - pos.x, gz - pos.z) < 0.6) return;
    goal = { x: gx, z: gz, stuck: 0, last: Infinity };
    marker.position.set(gx, footY + 0.08, gz); marker.visible = true;
  }

  function place(x, z, foot) { pos.set(x, 0, z); footY = foot; air = vy = 0; jump = false; vel.set(0, 0); goal = null; marker.visible = false; }
  function go(k) {
    // the foyer facing into the living room (ground) or the walkway over it (first floor)
    if (k === 'ff') { place(34.1, 22, L.ff); yaw = Math.PI; } else { place(47, 28, L.gf); yaw = Math.PI / 2 + 0.25; }
    pitch = -0.05;
  }
  function fit() {
    const a = innerWidth / innerHeight;                        // on a tall phone, widen the view
    camera.fov = Math.min(96, Math.max(70, (2 * Math.atan(0.6 / a) * 180) / Math.PI));
    camera.updateProjectionMatrix();
  }

  const want = new THREE.Vector2();
  function step(dt, f, r) {
    const crouch = keys.has('c');
    want.set(0, 0);
    if (goal) {
      const dx = goal.x - pos.x, dz = goal.z - pos.z, dist = Math.hypot(dx, dz);
      goal.stuck = dist > goal.last - 0.2 * SPEED * dt ? goal.stuck + dt : 0;
      goal.last = dist;
      if (dist < 0.3 || goal.stuck > 0.5) { goal = null; marker.visible = false; }
      else want.set(dx, dz).multiplyScalar(Math.min(SPEED * 1.3, dist * 3 + 1.2) / dist);
    } else if (f || r) {
      const mx = -Math.sin(yaw) * f + Math.cos(yaw) * r, mz = -Math.cos(yaw) * f - Math.sin(yaw) * r;
      want.set(mx, mz);
      if (want.lengthSq() > 1) want.normalize();
      want.multiplyScalar(SPEED * (crouch ? 0.5 : keys.has('shift') ? RUN : 1));
    }
    vel.lerp(want, Math.min(1, dt * 10));
    if (vel.lengthSq() < 1e-4 && !want.lengthSq()) vel.set(0, 0);
    // one axis at a time, so you slide along a wall instead of stopping at it
    const nx = pos.x + vel.x * dt, nz = pos.z + vel.y * dt;
    if (vel.x && !blocked(nx, pos.z, footY)) pos.x = nx; else vel.x = 0;
    if (vel.y && !blocked(pos.x, nz, footY)) pos.z = nz; else vel.y = 0;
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
    // a jump rides on top of the floor's height, so it works on the stair too
    if (vy || air) {
      air += vy * dt - 0.5 * GRAVITY * dt * dt; vy -= GRAVITY * dt;
      if (air <= 0) air = vy = 0;
    }
    eye += ((crouch ? CROUCH : EYE) - eye) * Math.min(1, dt * 12);
  }

  return {
    enter(k) {
      active = true;
      go(k === 'ff' ? 'ff' : 'gf');
      fit();
      roomText = ''; mapKey = ''; eye = EYE;
      showHelp(true);
      document.activeElement?.blur?.();                        // the Walk button: Space is for jumping now
      capture();                                               // allowed here because a click opened Walk
      showLock();
    },
    exit() {
      active = false; goal = null; marker.visible = false; keys.clear(); pad.x = pad.y = 0; ptr.move = ptr.look = null; stickRest();
      if (locked()) document.exitPointerLock();
      showHelp(false); hint('');
      camera.position.set(98, 62, 92); dispatchEvent(new Event('resize'));
    },
    resize: fit,
    update(dt) {
      const f = (keys.has('w') || keys.has('arrowup') ? 1 : 0) - (keys.has('s') || keys.has('arrowdown') ? 1 : 0) - pad.y;
      const r = (keys.has('d') || keys.has('arrowright') ? 1 : 0) - (keys.has('a') || keys.has('arrowleft') ? 1 : 0) + pad.x;
      if (f || r) { goal = null; marker.visible = false; }
      if ((jump || keys.has(' ')) && !air && !vy) vy = Math.sqrt(2 * GRAVITY * JUMP);   // held down: jump again on landing
      jump = false;
      // a slow frame is walked in several short steps: you cover the same ground as on a fast computer, and a
      // long step cannot carry you through a wall
      for (let left = Math.min(dt, 0.25); left > 1e-5; left -= STEP) step(Math.min(left, STEP), f, r);
      camera.position.set(pos.x, footY + air + eye, pos.z);
      camera.rotation.set(pitch, yaw, 0, 'YXZ');
      if (marker.visible) { marker.position.y = footY + 0.08; marker.material.opacity = 0.55 + 0.3 * Math.sin(performance.now() / 160); }
      showRoom(dt); drawMap();
    },
    get active() { return active; },
    get state() { return { x: pos.x, z: pos.z, footY, air, eye, yaw, pitch, goal: goal && { x: goal.x, z: goal.z } }; },
    set(x, z, foot, yw, pt) { place(x, z, foot); if (yw != null) yaw = yw; if (pt != null) { pitch = pt; clampPitch(); } },
    walkTo, go, keys,
  };
}
