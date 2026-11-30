// Render the walkthrough film from the app's film mode (software WebGL, frame by frame).
//   node tools/film_capture.cjs validate                      check every shot's path against walls and furniture
//   node tools/film_capture.cjs stills <outdir> [ids]         start / middle / end still of each shot (storyboard)
//   node tools/film_capture.cjs shots <outdir> [ids]          render shots to <outdir>/<id>.mp4 (skips finished ones)
//   node tools/film_capture.cjs hash                          same t twice must give the same frame
// Needs the built site served at FILM_URL (default http://localhost:4189/). Room-label positions for the overlay
// are written to <outdir>/<id>.labels.json.
const { chromium } = require("playwright");
const { spawn, spawnSync } = require("child_process");
const fs = require("fs");
const crypto = require("crypto");

const [mode, out = "film-out", ...ids] = process.argv.slice(2);
const URL = process.env.FILM_URL || "http://localhost:4189/";
const W = +(process.env.FILM_W || 1920), H = +(process.env.FILM_H || 1080), FPS = 24;

(async () => {
  const b = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const p = await b.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  p.on("pageerror", (e) => console.log("page error:", e.message));
  await p.goto(`${URL}?film&w=${W}&h=${H}`, { waitUntil: "load", timeout: 180000 });
  await p.waitForFunction(() => window.film, null, { timeout: 240000 });
  await p.evaluate(() => window.film.ready);
  const shots = (await p.evaluate(() => window.film.shots)).filter((s) => !ids.length || ids.includes(s.id));
  const shoot = async (t) => {
    const info = await p.evaluate((t) => window.film.seek(t), t);
    const png = await p.screenshot({ type: "png", timeout: 600000 });
    return { info, png };
  };

  if (mode === "validate") {
    const issues = await p.evaluate(() => window.film.validate());
    console.log(issues.length ? issues.join("\n") : "all paths clear of walls and furniture");
  } else if (mode === "hash") {
    const h = async (t) => crypto.createHash("md5").update((await shoot(t)).png).digest("hex");
    const a = await h(30.5), c = await h(12.0), a2 = await h(30.5);
    console.log(`t=30.5: ${a}\nt=12.0: ${c}\nt=30.5 again: ${a2}\n${a === a2 && a !== c ? "deterministic" : "NOT deterministic"}`);
  } else if (mode === "stills") {
    fs.mkdirSync(out, { recursive: true });
    for (const s of shots) {
      for (const [tag, f] of [["a", 0.02], ["b", 0.5], ["c", 0.98]]) {
        const t = s.start + (s.end - s.start) * f;
        const { info, png } = await shoot(t);
        fs.writeFileSync(`${out}/${s.id}-${tag}.png`, png);
        if (info.labels.length) fs.writeFileSync(`${out}/${s.id}-${tag}.labels.json`, JSON.stringify(info.labels));
      }
      console.log("stills", s.id);
    }
  } else if (mode === "shots") {
    fs.mkdirSync(out, { recursive: true });
    for (const s of shots) {
      const file = `${out}/${s.id}.mp4`;
      const n = Math.round((s.end - s.start) * FPS);
      if (fs.existsSync(file)) {
        const r = spawnSync("ffprobe", ["-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", file]);
        if (+String(r.stdout).trim() === n) { console.log(`${s.id}: done already (${n} frames)`); continue; }
      }
      const t0 = Date.now();
      const ff = spawn("ffmpeg", ["-v", "error", "-y", "-f", "image2pipe", "-framerate", String(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", `${file}.part.mp4`], { stdio: ["pipe", "inherit", "inherit"] });
      const labels = [];
      for (let i = 0; i < n; i++) {
        const { info, png } = await shoot(s.start + i / FPS);
        if (info.labels.length) labels.push({ i, labels: info.labels });
        if (!ff.stdin.write(png)) await new Promise((r) => ff.stdin.once("drain", r));
        if (i % 24 === 0) console.log(`${s.id}: ${i}/${n} frames, ${((Date.now() - t0) / 1000 / (i + 1)).toFixed(1)} s/frame`);
      }
      ff.stdin.end();
      await new Promise((r) => ff.on("close", r));
      fs.renameSync(`${file}.part.mp4`, file);
      if (labels.length) fs.writeFileSync(`${out}/${s.id}.labels.json`, JSON.stringify(labels));
      console.log(`${s.id}: ${n} frames in ${((Date.now() - t0) / 1000).toFixed(0)} s`);
    }
  }
  await b.close();
})();
