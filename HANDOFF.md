# Handoff: the house film and the new interior look (paused 30 Nov 2026)

Read this first when the work restarts. It holds what the owner decided, what exists, what was measured, and the
next steps. Everything is on the **`blender`** branch. It already contains the `film` branch (the browser film mode,
titles layer and music).

**Status:** paused by the owner on 30 Nov 2026. The cloud machine had no graphics card, so a full-quality film would
have taken weeks. The film will be made later on a laptop with a GPU.

**Since then (2-3 Dec 2026):** a first-cut film was rendered on the processor (section 4), and the owner changed
direction: instead of waiting for film renders, **walk through the house on the website with the film's look**.
That is built (section 8) on the branch `claude/beautiful-hopper-jg2dsk`. On 3 Dec 2026 the owner said to put it
on the main site, so `main` now carries it. The owner then tried it on a computer: it loaded, but walking was slow,
and they asked for game-style controls. Both are answered in section 8, "Walk controls and speed"; the speed part
is not yet confirmed on the owner's computer.

## 1. Branches and the live site

| Branch | What | State |
|---|---|---|
| `main` | The interactive 3D model, live at **houseplann.vercel.app** (Vercel deploys `main`) | Has the detailed Walk model since 3 Dec 2026 (the owner asked for it), and the game-style controls and speed measures (the owner tests on the main site and asked for them). Push to `main` only with the owner's OK. |
| `film` | `?film` mode in the web app (fixed shots, deterministic seek), `tools/film_capture.cjs`, titles layer `tools/film/titles.html` + `tools/film_titles.cjs`, music `tools/film_music.py` | Its storyboard was **rejected** (see 2) |
| `blender` | The house rebuilt in Blender (Cycles), restyled, plus this handoff, the design brief and the test renders | Merged into the branch below |
| `claude/beautiful-hopper-jg2dsk` | Everything in `blender`, plus the first-cut film tools, the new Walk controls and the detailed Walk model with baked light | **Continue here.** Every push gets a Vercel preview address. |

## 2. What the owner said and decided (in order)

1. **Owner's choices for the drawings**: walkway over the living room, seat steps, windows we place, and the look
   "modern, wood + stone". These are in `README.md`.
2. **The browser (WebGL) film was rejected, 2 out of 10**: "I didn't like the design… look at how other videos
   are… how crazy they look, how good, well painting… whole interior". So the film moved to Blender Cycles
   (photoreal), styled after a study of real archviz films.
3. **References**: the owner asked for real reference videos to be studied, nine public YouTube films. The study's
   findings are in `docs/film/BRIEF.md`. The videos themselves are not in this public repo.
4. **Colours** (owner: "a good ass interior… light beige type colours paint… and the colour that is trending right
   now… point blank", so we decide). Chosen:
   - **Walls:** light warm beige **#E8DCCA** (#DCCCB4 where the wall is in shade).
   - **Ceilings:** warm white **#F4EFE6**.
   - **Accent:** **one sage green feature per room, #9AA58A**: the sage L-sofa in the living room, the sage wall
     behind the bed in the master, sage lacquered shutters in the kitchen.
   - **Materials:** teak, light honed stone, terracotta only in small touches.
   - **Light:** warm 2700–3000 K, in layers (pendants, lamps, coves).
5. **Film stopped** (30 Nov): too slow on the cloud CPU. Restart on a GPU laptop.
6. **Website**: the owner asked to put the new look into the live 3D model, then paused it so everything could be
   saved first.
7. **Walk instead of film** (3 Dec): "the rendering in Blender for videos takes time and GPU, or a proper 3D model
   of website, a walk through WASD where I can see by walking", and "need to improve the UX/UI of walk". Both are
   done on the work branch: the Walk controls (tap the floor, the map, two-finger touch) and the detailed model
   (section 8).
8. **After trying it on the main site** (3 Dec): "it loads but walking is slow on my pc and add proper like
   minecraft type space jump and to see 360 mouse and more". Done the same day (section 8, "Walk controls and
   speed"): the mouse is captured and looks all round, Space jumps, Shift runs, and the picture is drawn with
   fewer pixels when the frame rate drops. Which graphics chip the owner's computer has is not known.

## 3. What exists (renders in `docs/film/media/`)

| File | What |
|---|---|
| `living-beige-sage-1080p.jpg` | **Living room, final look** (beige + sage, L-sofa, leather lounge chair, arc lamp, art, sheers), Cycles 1920x1080 |
| `living-round1-1080p.jpg` | Living room, first Blender round (before the beige/sage restyle) |
| `front-round1-1080p.jpg` | Front of the house, first round. The car is crude, the hedges are boxes and the wall-washer lights don't show in the sun; it still needs a garden. |
| `test-C-still-with-camera-drift-720p.mp4` | 3 s test: one quality still with a slow camera slide made from its depth (2.5D) |
| `test-B-every-frame-720p.mp4` | 1 s test: every frame rendered cheaply (16 samples, 720p); stopped after 23 frames |

The master bedroom and the dining + island kitchen are **built and styled** in `tools/blender/build_scene.py`, with
the shots `master` and `kitchen`, but were **never rendered at final quality**. Their latest styling is in commit
c483216 (pillows, corner teak unit, wardrobe grain).

## 4. How to run it on a laptop with a graphics card

**Free cloud GPUs (2 Dec 2026): both closed.** The owner could not get a free Colab GPU. Kaggle's free GPUs cancel
Blender within two minutes, and its staff say rendering is not allowed there (`tools/kaggle/README.md`), so do not use
Kaggle. The cheapest route is Lightning AI's free $30 of credits (about $8 of it), then a rented card for a few hundred rupees; `tools/kaggle/README.md` has the setup. What is left: a rented card (about $0.30–0.40 an hour for an RTX 4090, a few dollars for the film), a
friend's PC with an RTX card, or this cloud machine's processor (slow, 720p). `tools/kaggle/run.sh` does steps 1–5
below by itself on any Linux machine and also renders the film.

**First-cut film (made 2-3 Dec 2026, sent to the owner as a file):** 42 s, 1280x720, 16 samples, all 936 frames
rendered on this cloud machine's processor in about 9.5 hours (20-65 s a frame), with music, title and end card.
- `tools/blender/film_shots.py`: 10 shots, 39 s + end card, from the four built views (front, living, dining +
  kitchen, master). The remaining 17 shots of the brief's list need rooms that are not built.
- `film.py` renders a shot and resumes; `film_assemble.py` cuts, dips to black, adds title, end card and the music
  from `tools/film_music.py`.
- 27 frames came out broken (black railing, black walls, lamps off). The likely cause, a Blender image loaded and
  removed between renders, is fixed in `film.py`; `film_check.py` finds such frames and `run.sh` renders them again.
- The machine restarted three times; frames on disk survived each time and the render resumed.
- Not done: the owner has not yet said what they think of it. A full-quality 1080p film still needs a graphics card.

1. Install **Blender 5.2 LTS** from blender.org. Add shapely to Blender's own Python:
   `"<Blender folder>/5.2/python/bin/python" -m pip install shapely`.
   (Or use Python 3.13 with `pip install bpy==5.2.5 shapely`, which is what the cloud used.)
2. `git clone https://github.com/abuzar310/houseplann && cd houseplann && git checkout blender`
3. Fetch the extra CC0 models and fabrics from Poly Haven (about 85 MB):
   `python tools/blender/fetch_assets.py .cache/blender-assets`
4. Test the graphics card with a tiny render. The output must say `render device: OPTIX: NVIDIA GeForce RTX …`:

   ```bash
   blender -b -P tools/blender/build_scene.py -- --extra .cache/blender-assets --shot living --res 480x270 --samples 16 --device OPTIX --out out
   ```

   `--device` (CPU, AUTO, OPTIX, CUDA, HIP, ONEAPI, METAL; or `HOUSE_DEVICE`) was added last, on 30 Nov.
   **It has not been run on a real graphics card yet.** If a card is asked for but not found, it renders on the CPU
   and says so.
5. Render the final stills:

   ```bash
   blender -b -P tools/blender/build_scene.py -- --extra .cache/blender-assets --shot master --res 1920x1080 --samples 128 --device OPTIX --out out
   ```

   Use the same command with `--shot kitchen`, `living` and `front`. `--blend out/x.blend` also saves the scene to
   open in Blender, and `--set lens=24` overrides one value of a shot.

## 5. Measured times, and estimates for an RTX 3050 (6 GB)

Measured on the cloud machine, a 4-core Xeon at 2.3 GHz with no graphics card:
- **Final stills (1920x1080):**
  - living, 128 samples: 734 s;
  - front, 192 samples: 651 s;
  - restyled living: 1185 s, with the machine shared.
- **Format tests** (`tools/blender/film_tests/README.md`):
  - quality still 2400x1080: 971 s;
  - cheap frame 1280x720: about 33 s;
  - EEVEE: 30–500 s a frame (unusable without a graphics card).

For a film of about 90 s (24 fps, 2,160 frames):

| Method | Cloud CPU | RTX 3050 6 GB (estimate) |
|---|---|---|
| Full quality, every frame | 3–4 weeks | about 1–1.5 days (about 15 h with fewer samples + denoiser) |
| One quality still per shot + 2.5D camera slide | about 9 h | under 1 h |
| Every frame at 720p, 16 samples | about 20 h | about 1.5 h |
| EEVEE (a step below Cycles) | not usable | about 1–2 h |

The estimates come from Blender's public benchmark (opendata.blender.org: RTX 3050 laptop about 1,620 points with
OptiX in Blender 4.5, the desktop 8 GB card about 2,000). The cloud CPU was estimated at about 100–120 points, not
measured. So the card should be about 12–18x faster. A laptop card can slow down when hot on long renders: plan on
the longer end. The scene used about 2 GB of memory on the CPU, so it should fit in 6 GB of graphics memory.

## 6. Next steps, in order

1. **Check the card** (step 4 above). Then render `master` and `kitchen` at final quality and look at them beside
   the reference frames named in `docs/film/BRIEF.md` section 10.
2. **Style the other rooms** as in BRIEF section 4, in the same palette:
   - foyer, stair, walkway, sitting room with seat steps, balcony;
   - the front: a garden, real hedges, a better car, a blue-hour version for the finale.
3. **The film** (BRIEF sections 1b, 5, 8, 9):
   - **Shots:** 27 shots on 3 s music bars, about 93 s (shot list in BRIEF section 9).
   - **Camera:** constant-speed moves cut mid-move with no easing. Sideways about 2.2 % of the frame width per
     second, push-ins about 4.2 % scale per second, about 10–15 cm/s at 24 mm. Lens 24–28 mm at 1.1–1.5 m with
     straight verticals, and 85–100 mm details with shallow depth of field.
   - **Cuts:** hard cuts and a dip to black between floors; no dissolves.
   - **Titles:** `tools/film/titles.html` (update its SHOT list to the new timing).
   - **Music:** `tools/film_music.py` (80 bpm, 3 s bars). It imports `tools/bed.py` from the abuzar-video-studio
     repo.
   - **Sound:** -14 LUFS.
   - **Delivery:** the film goes to the owner as a file, not into this public repo.
4. **Website**: the new look is in Walk (section 8). Still to do there:
   - the owner tries it on a real phone (speed and loading were only checked in a software browser);
   - the owner says whether Walk is now smooth on their computer. If not, ask them to press **P** in Walk and
     read out the line at the bottom left (frame rate, sharpness, graphics chip);
   - it is on `main` since 3 Dec 2026; later changes go to `main` only after the owner says yes;
   - style the other rooms in Blender (step 2): the website then gets them by baking again;
   - a night bake, and the detailed model in the 3D view (it needs the walls cut for the floor views).

## 7. Rules that stay

- This repo is **public**. Never commit:
  - the architect's PDFs (they carry a "not to be copied" note);
  - the reference videos or frames from them;
  - the finished film. Since 7 Dec 2026 the owner wants it on the website: a 17 MB web copy is a file on the
    Releases page (tag `film-first-cut`), and the **Film** button on the site plays it from there. A new cut is
    uploaded to a release, never committed. GitHub serves it as a download type; it plays in Chrome, and was not
    tried in Safari (the player has a Download link beside it).
- Everything not on the drawings is a design suggestion: furniture, finishes, lights, trees, the car. It is listed
  in `DESIGN_NOTES` at the end of `build_scene.py`. Room sizes and levels come only from `public/plan.json`.
- All models and textures are Poly Haven CC0 (`public/assets/CREDITS.md`, `tools/blender/fetch_assets.py`). The
  teak texture comes from Abuzar Industries' own yard footage.


## 8. The detailed model in Walk (3 Dec 2026)

Walk mode by day shows the Blender scene itself, with Cycles' light stored in it. `README.md` has the summary and
the commands; this is what a person continuing the work needs to know.

**Files**
- `tools/web_furniture.cjs`: exports the website's own furniture for the rooms the Blender scene leaves empty
  (bedrooms 2 and 3, bathrooms, lounge, gym, balcony). Pieces made of the app's materials carry the material's key
  (`M:teak`), and Blender swaps in its own material of that key.
- `tools/blender/export_web.py`: builds the scene, imports that furniture, adds a ceiling light to every indoor
  room without a lamp, then bakes and writes `house.glb`, one `.npy` light picture per group and `bake.json`.
- `tools/blender/pack_web.py`: turns those into `public/assets/baked/` (WebP lightmaps, a smaller `house.glb`).
- `src/baked.js`: loads it when Walk is first opened and draws it.

**How the export sorts the scene**
| Group | What | Light |
|---|---|---|
| `lm_a` | ground-floor structure and built-ins | lightmap 2048 px, about 2.7 cm a texel |
| `lm_b` | first-floor structure and roof | lightmap 2048 px, about 3.2 cm |
| `lm_c` | the site: ground, road, compound walls | lightmap 1024 px, about 14 cm |
| `lm_d` | furniture with few triangles | lightmap 2048 px, about 2.2 cm |
| `vc` | dense things (over 1000 triangles per square metre): cushions, plants, decor | per vertex |
| `clear`, `lamps` | glass and water; glowing parts | none |
| shared | trees, shrubs and planter flowers placed many times | a simple shade per vertex |

**Things that were not obvious**
- Cycles does not denoise what it bakes. The script calls Open Image Denoise from Blender's own library folder
  (Linux file names; elsewhere it skips the step and says so, and the bake then needs far more samples).
- Thin dark lines at wall joints had two causes, both handled in `pack_web.py`:
  - The house is built of boxes. Where the corner of one box sits part-way along the edge of the next (a lintel
    against a full-height piece of wall), the browser leaves hairline gaps along that edge, and the box end
    buried behind shows through. Buried faces get no light in the bake, so the gaps were black. Now buried
    texels take the light of the lit part of their own piece, or an ordinary amount where the whole piece is
    buried. For the same reason buried faces are kept in the model: without them the gaps would show the sky.
  - The outermost ring of texels of each lit patch also covers a strip inside the next wall, so it came out
    too dark by an uneven amount (a wavy dark edge in every room corner). That ring now takes the value of the
    texels just inside it (`trim`).
- A surface that folds over itself shows as a hole in a browser, which draws one side only. The hedges did
  (long thin cells pushed about by a displacement); they now have cells of about 15 cm.
- The square holes that stayed in the front hedge had another cause. The export used to delete faces that no
  camera position could see. It tested points on a flat stand-in of each face; on a warped hedge face those
  points lay behind the face itself, so the face counted as hidden and was deleted. The step also gave a
  different result on every run. It is removed (second bake of 3 Dec): two exports of the same scene are now
  identical, which `--reuse` needs.
- The sky photo has a sun of its own. `src/env.js` turns the sky picture and the sky light about the vertical so
  that this sun stands on the compass bearing of the model's sun; before, the sky was brightest in the north-east
  while the shadows said south-east.
- `--reuse OLD_OUT` on the export takes the light of every group whose shape and lightmap layout are unchanged
  from an earlier bake. After a small change (the stair rail), only the changed group is baked again.
- Light is stored as a logarithm in 8 bits per channel (0.012 to 16, in Blender's units for a white surface).
  Lossy WebP at quality 94 was compared with lossless on screenshots: no visible difference, a quarter of the size.
- Every material becomes a plain one for glTF: flat colours stay, tiled or procedural ones are baked to one
  repeat of their pattern, object-space patterns (quartz, hedge) become their mean colour.
- The big tree has a million triangles in the film. For the website its leaves are thinned and enlarged
  (`THIN` in `export_web.py`).
- The camera settings per room come from white balls the bake lights at eye height (`room_probes`). `src/baked.js`
  turns a reading into an exposure and a white balance (`readRooms`); the two anchors, a lamp-lit room and open
  sunlight, were set by eye against the film's frames.

**Measured (4-core Xeon, no graphics card), first bake of 3 Dec 2026:** 63 minutes for the whole bake at 192
samples (ground floor 19 min, first floor and roof 15 min, furniture 11 min, per-vertex light 13 min, the rest is
setup). The second bake that day reused the per-vertex light with `--reuse` and took 46 minutes.
The download is 9.5 MB on a computer and 8.8 MB on a phone (the model is 8.2 MB of that). In a software browser it
loads in about 30 s and draws about 145 batches and 360 000 triangles in a typical view.

### Walk controls and speed (3 Dec 2026, after the owner tried it)
The owner's words: "it loads but walking is slow on my pc and add proper like minecraft type space jump and to see
360 mouse and more". `README.md` lists the keys. What is behind them:

- **Mouse:** `src/walk.js` asks the browser to capture the mouse (pointer lock) when Walk opens and on a click on
  the view. Esc frees it; that is the browser's doing and cannot be changed. If the browser refuses a click's
  request, that click walks to its spot instead, as it did before.
- **Jump:** a height above the floor (`air`) on top of the floor-following that was there, so the stair and the
  room levels work as before. 1.9 ft high: the eye stays under an 8 ft door head.
- **Speed of walking:** 8.5 ft/s, 14.9 with Shift (it was 6.5 and 11.7). The main loop used to cap a frame at
  0.05 s, so below 20 frames a second you walked slower than the clock. Now `walk.update` takes the real time and
  walks it in steps of at most 1/50 s: measured 7.8 ft in the first second at 60, 10 and 5 frames a second alike,
  and a run into a wall stops at the same place.
- **Frame rate** (`pace` in `src/main.js`): the middle frame time of each second decides. Under 42 frames a
  second the pixel ratio goes down (to about 400 lines at least); above 57 it tries one step up and keeps it only
  if the rate holds. A step down that buys less than 8 % is taken back (the slow part is then not the pixels).
- **Less work per frame:** the sun's shadow maps are drawn on change and twice a second, not every frame (they
  were the biggest cost before the detailed model has loaded, and in the 3D view); the canvas no longer keeps its
  picture between frames except for tests and the film; no blur behind the Walk panels; the simple model's
  pictures are freed while the detailed one shows, on every device.
- **No graphics acceleration:** the name of the graphics chip is read at start. A software renderer gets no
  edge smoothing, pixel ratio 1, the half-size lightmaps, a 2048 shadow map, and a note in Walk. In the software
  browser here this took the living room from about 1 to about 3 frames a second at 1280 × 720.
- **Not done:** fewer triangles or cheaper materials for slow chips. Timing in the software browser says little
  about a real chip, so wait for the owner's readout (the **P** key) before doing more.
- **First run on a real graphics card (7 Dec 2026, RTX 3080 Ti, Chrome-based browser, 1280 × 720):** Walk drew
  **106 frames a second at 100 % sharpness**, in the living room and at the front (about 230 batches, 495 000
  triangles; one frame takes under 1 ms to draw). So on a real card Walk is not slow; the owner's readout (**P**)
  is still needed for their own computer. Set beside the film's four views from the same camera positions, the
  living room, dining + kitchen and master bedroom match the film closely. The front was washed out for one
  reason, now fixed in `src/baked.js`: a jump from a room straight to the road kept the room's exposure, because
  the road is in no room. A place beyond the plot now takes the front yard's daylight settings.
- **Seen on that run, not fixed:** black strips across the first-floor corridor floor at two openings (toward the
  family lounge); the film's front is at 7:15 solar with a warmer, lower sun than the bake's 8:00.
- **Seen while testing:** with the mouse you can now look nearly straight up. A few hairlines one pixel wide show
  at wall and ceiling joints (the sky behind a joint between two boxes that only touch).
