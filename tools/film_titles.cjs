// Render the film's text layer (tools/film/titles.html) to transparent frames.
//   node tools/film_titles.cjs video <labels-dir> <out.mov>        the whole film, 24 fps, PNG-in-MOV with alpha
//   node tools/film_titles.cjs still <t> <out.png> [labels.json] [scale]   one frame (for the storyboard)
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");

const [mode, a1, a2, a3, a4] = process.argv.slice(2);
const page = "file://" + path.resolve(__dirname, "film/titles.html");

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  await p.goto(page);
  await p.evaluate(() => window.__ready);
  if (mode === "still") {
    const labels = a3 && a3 !== "-" ? JSON.parse(fs.readFileSync(a3, "utf8")) : [];
    await p.evaluate(([t, l, s]) => window.render(t, l, s), [Number(a1), labels, Number(a4 || 1)]);
    await p.screenshot({ path: a2, omitBackground: true });
  } else if (mode === "video") {
    const dur = await p.evaluate(() => window.DURATION);
    const n = Math.round(dur * 24);
    // per-frame room labels for the plan-view shots, written by film_capture.cjs (<shot>.labels.json)
    const shots = await p.evaluate(() => Object.entries(SHOT)); // eslint-disable-line no-undef
    const labelsAt = {};
    for (const [id, [start]] of shots) {
      const f = path.join(a1, `${id}.labels.json`);
      if (!fs.existsSync(f)) continue;
      for (const { i, labels } of JSON.parse(fs.readFileSync(f, "utf8"))) labelsAt[Math.round(start * 24) + i] = labels;
    }
    const ff = spawn("ffmpeg", ["-v", "error", "-y", "-f", "image2pipe", "-framerate", "24", "-i", "-", "-c:v", "png", "-pix_fmt", "rgba", a2],
      { stdio: ["pipe", "inherit", "inherit"] });
    for (let i = 0; i < n; i++) {
      await p.evaluate(([t, l]) => window.render(t, l, 1), [i / 24, labelsAt[i] || []]);
      const png = await p.screenshot({ omitBackground: true });
      if (!ff.stdin.write(png)) await new Promise((r) => ff.stdin.once("drain", r));
    }
    ff.stdin.end();
    await new Promise((r) => ff.on("close", r));
    console.log(`${a2}: ${n} frames`);
  }
  await b.close();
})();
