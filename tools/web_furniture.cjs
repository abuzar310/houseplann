// The website's own furniture for the rooms the Blender scene leaves empty (bedrooms, bathrooms, gym, lounge ...),
// saved as one glTF file so that tools/blender/export_web.py can bake it together with everything else.
//
//   npm run dev                                   (in another terminal)
//   node tools/web_furniture.cjs OUT/furniture.glb [http://127.0.0.1:5173/]
//
// Needs Playwright (npm i -D playwright, or a global one on NODE_PATH). Pieces whose material is one of the app's
// own (src/materials.js) are exported with just that material's key as the name ("M:fabric"): the Blender script
// swaps in its own material of the same key.
const fs = require('fs');
const { chromium } = require('playwright');

const out = process.argv[2];
const url = process.argv[3] || 'http://127.0.0.1:5173/';
if (!out) { console.error('usage: node tools/web_furniture.cjs OUT.glb [url]'); process.exit(2); }
// rooms the Blender scene furnishes itself
const SKIP = { gf: '^(Living|Dining|Kitchen|Store|Porch|Pebble court|Indoor garden|Front yard|Parking)$', ff: '^Master bedroom$' };

(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage();
  await page.goto(url, { waitUntil: 'networkidle', timeout: 120000 });
  await page.waitForFunction(() => window.__app && window.__app.furniture, null, { timeout: 120000 });
  const res = await page.evaluate(async (SKIP) => {
    const a = window.__app, THREE = a.THREE;
    await a.furniture.ready;
    const { GLTFExporter } = await import('/node_modules/three/examples/jsm/exporters/GLTFExporter.js');
    const inPoly = (x, z, poly) => {
      let c = false;
      for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
        const [xi, zi] = poly[i], [xj, zj] = poly[j];
        if ((zi > z) !== (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) c = !c;
      }
      return c;
    };
    const keyOf = new Map(Object.entries(a.M).map(([k, m]) => [m, k]));
    const plain = new Map();
    const swap = (m) => {
      const k = keyOf.get(m);
      if (!k) return m;
      if (!plain.has(k)) plain.set(k, new THREE.MeshStandardMaterial({ name: `M:${k}`, color: m.color }));
      return plain.get(k);
    };
    const root = new THREE.Group();
    const kept = [], skipped = [];
    a.scene.updateMatrixWorld(true);
    for (const k of ['gf', 'ff', 'roof']) {
      for (const child of a.furniture[k].children) {
        const c = new THREE.Box3().setFromObject(child).getCenter(new THREE.Vector3());
        const room = k === 'roof' ? null : a.plan.floors[k].rooms.find((r) => inPoly(c.x, c.z, r.poly));
        if (room && new RegExp(SKIP[k]).test(room.name)) { skipped.push(room.name); continue; }
        const copy = child.clone(true);
        copy.traverse((o) => { if (o.isMesh) o.material = Array.isArray(o.material) ? o.material.map(swap) : swap(o.material); });
        root.add(copy);
        kept.push(room ? room.name : k);
      }
    }
    const buf = await new GLTFExporter().parseAsync(root, { binary: true });
    const bytes = new Uint8Array(buf);
    let s = '';
    for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return { b64: btoa(s), kept, skipped };
  }, SKIP);
  fs.writeFileSync(out, Buffer.from(res.b64, 'base64'));
  const count = (list) => Object.entries(list.reduce((m, n) => ({ ...m, [n]: (m[n] || 0) + 1 }), {})).map(([n, c]) => `${n} ${c}`).join(', ');
  console.log(`wrote ${out}: ${(fs.statSync(out).size / 1e6).toFixed(1)} MB`);
  console.log(`kept: ${count(res.kept)}`);
  console.log(`left to the Blender scene: ${count(res.skipped)}`);
  await browser.close();
})();
