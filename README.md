# Sri Afsar Residence: interactive 3D

A walk-through 3D model of the G+1 house on the 64' x 40' plot in Chitradurga. It is rebuilt (November 2026) from the
architect's approved plans, "GF PLAN OPT 01" and "FF PLAN OPT 01" (Vinay Consultancy), replacing the first model.

![front](plan/checks/view-front.jpg)

> **New interior look (Dec 2026):** Walk now shows the detailed, styled house (beige + sage, teak, stone) with its
> light worked out beforehand in Blender: see "The detailed model in Walk" below. The Blender scene, the film made
> from it and the next steps are in [`HANDOFF.md`](HANDOFF.md).

## What you can do
- **Whole house / Ground / First:** the whole house, or one floor at a time with the walls cut at about 8 ft
  (a dollhouse view).
- **3D / Plan / Walk:**
  - **3D:** orbit around the house.
  - **Plan:** a top view like the drawing, with every room's size.
  - **Walk:** go through at eye height and use the stair. By day, Walk shows the detailed model (it loads when
    you first open Walk; a line at the bottom shows the progress).
    - Computer, as in a game: the mouse looks around (it is captured when you open Walk; **Esc** frees it, a
      click on the view takes it back). W A S D or the arrow keys move, **Shift** runs, **Space** jumps,
      **C** crouches. A click walks to the spot in the middle of the view. **1** and **2** go to the ground and
      the first floor; **[** and **]** make the mouse slower or faster.
    - Computer, with the mouse free: drag to look, and use the map and the buttons.
    - Phone: left thumb to move, drag with another finger to look, tap the floor to walk there.
    - Both: tap a room on the small map to jump to it; **Ground** and **First** switch floors; the room's name
      shows at the top left.
- **Labels, Roof, Furniture:** show or hide each. **Night:** the house lit at night.
- **HD:** soft shadows in corners. It is on by default on a computer and off on a phone.
- Click a floor to see that room's size and area.

Tested with a scripted walk: ground floor, up the stair (landing at 7'-6"), first floor, and back down, with no jumps.
The walk controls were also driven in a desktop browser (mouse capture, keys, jump, the buttons) and in a
phone-sized touch browser (two fingers at once, tap to walk, the map).
The screenshots were rendered in a software browser, so speed is still to be confirmed on a real computer and a
real phone.
On phones the corner shadows are off and the night view lights only the floors in view.

### Staying smooth on a slower computer
- **Fewer pixels when needed:** when frames come slower than about 40 a second, the picture is drawn with fewer
  pixels (softer, quicker), down to about 400 lines; when there is time to spare it goes back up.
- **Same walking speed at any frame rate:** a slow frame is walked in several short steps.
- **Shadows drawn on change:** the sun's shadows are drawn again only when something changes, not on every frame.
- **No graphics acceleration:** a browser that draws with the processor gets a lighter picture (no edge smoothing,
  smaller light pictures) and a note in Walk that says how to switch acceleration on.
- **P** shows the frame rate, the sharpness in use and the name of the graphics chip.
- Address options: `?pace=0` keeps full sharpness; `?lite=1` or `?lite=0` forces the lighter picture on or off.

## The detailed model in Walk
A browser cannot trace light the way a film renderer does. So the light is worked out once, in Blender (Cycles), and
stored with the model; the browser only has to draw it.

- **What it is:** the scene the film was rendered from (`tools/blender/build_scene.py`): the styled living room,
  dining and kitchen, master bedroom and the outside. The other rooms get the website's own furniture and a plain
  ceiling light each.
- **Stored light:** the sky's light, every lamp's light and all bounced light.
  - Walls, floors, ceilings and plain furniture: four lightmap pictures.
  - Cushions, plants and other finely shaped things: a value per corner point of the mesh.
  - Trees and shrubs outside, placed many times: one shared model each with a simple shade.
- **Live in the browser:** the sun's direct light, with one shadow picture drawn once, so sun patches stay sharp.
- **Camera:** the bake puts a light meter in every room. The exposure and the white balance ease toward the
  values of the room you stand in, as a camera's would.
- **Size:** about 10 MB for a computer and 9 MB for a phone (which gets half-size lightmaps).

To make it again (Blender 5.2, Node, Python with numpy and Pillow; about an hour on a 4-core processor):

```bash
python3 tools/blender/fetch_assets.py .cache/blender-assets           # once: extra CC0 models and fabrics
npm run dev                                                            # in another terminal
node tools/web_furniture.cjs out/furniture.glb                         # the website's furniture for the other rooms
blender -b --factory-startup --python-exit-code 1 -P tools/blender/export_web.py -- \
    --extra .cache/blender-assets --out out --samples 192 --furniture out/furniture.glb
python3 tools/blender/pack_web.py out                                  # -> public/assets/baked/
```

Two options on the Blender line:
- `--quick` runs every step in about five minutes, with coarse light: use it to test a change.
- `--reuse OLD_OUT` takes the light of the parts that did not change from an earlier bake's folder.

Limits, as of 3 Dec 2026:
- Day only. With **Night** on, Walk shows the simple model.
- 3D and Plan still show the simple model, because they cut the walls and hide floors.
- It was tested in a software browser at computer and phone sizes, not yet on a real phone. On the owner's
  computer it loaded but walked slowly (3 Dec 2026); the speed measures above answer that and are not yet confirmed there.

## Where the geometry comes from
The plan PDFs are AutoCAD vector plots. `tools/extract_plan.py` reads their lines directly instead of tracing a
picture:
- **Colours:** black = walls, red = open-to-below marks, blue = stair treads.
- **Scale:** calibrated on the 64' x 40' plot. Across and down agree to 0.2 %.
- **Units:** every line is converted to feet.

Every one of the 41 dimensions written on the two drawings matches the result within 0.1 inch
(`plan/dimension-check.txt`, by `tools/check_dims.py`). `plan/checks/overlay-check.jpg` draws the PDFs' wall lines over
the model's plan view: they sit on the model's walls.

`plan/PROBLEMS.md` lists what was wrong with the first model. The main problems:
- the kitchen, dining, balcony and corridor were feet off;
- the compass was misread;
- the wrong part was double height;
- the windows were invented.

The PDFs themselves are not in this repository: the repository is public, and the drawings carry the consultant's
"not to be copied" note. Run the tools with your own copies of the drawings:

```bash
python3 tools/extract_plan.py "GF PLAN OPT 01 AFSAR.pdf" "FF PLAN OPT 01 AFSAR.pdf"   # -> plan/extracted.json
python3 tools/check_dims.py                                                      # written dims vs lines
python3 tools/build_plan.py                                                      # -> public/plan.json
```

## What is not on the drawings (decided, change in `tools/build_plan.py`)
- **Owner's choices (30 Nov 2026):**
  - **Above the living room:** a 5'-3" walkway over the middle, with both sides open to below.
  - **Cubical sitting:** the three L-lines are seat steps.
  - **Windows:** placed by us, because the drawings show none. They use the sizes in the drawings' opening
    schedule and are listed in `WINDOWS`.
  - **Look:** modern, with wood and stone.
- **Heights:** 1'-6" plinth and 11'-0" floor to floor, from the 24 stair risers at 5½". Doors 8'-0" high, as in
  the schedule. 3'-6" parapet.
- **Outside the drawings:** the compound walls and gates, the facade finishes (stone, teak cladding, teak fins) and
  all furniture are suggestions.
- **Compass:** the north arrow points right on the sheets. So in the model the road side faces east, and the sun is
  placed for Chitradurga (14.2° N).
- **Other readings of the drawings, to confirm:**
  - The road is on the sheets' bottom (east) side: the parking and the entrance steps open that way.
  - Glass at three single lines on the drawings: a sliding door from the dining room to the pebble court, a fixed
    panel between the living room and the indoor garden, and a glass door from each walk-in wardrobe to the side
    sit-out.
  - The first-floor strip over the utility is open to the sky.
  - The 3'-6" strip in front of the living room on the first floor is a planter ledge.
  - The 1 ft band between the pool and the parking is a 4 ft screen wall.
  - The 6" north boundary line is a 6'-6" compound wall.
  - The unlabelled 4'-7½" x 5'-0" room beside the kitchen is a store.
  - The pool is under the first-floor cubical sitting, as the two drawings place them.

## Run it
```bash
npm install
npm run dev        # http://localhost:5173
npm run build      # static site in dist/
```
For a host that serves only common file types: the app lights the scene from the sky JPEG when the `.hdr` is
missing, and loads `<model>_1k.json` (the glTF with its data inside) when the `.gltf` is missing.

Assets (CC0 textures, sky and models from Poly Haven, plus teak texture from Abuzar Industries' own yard footage) are in
`public/assets/`; `tools/fetch_assets.py` and `tools/optimize_assets.py` re-create them (about 12 MB). Credits:
`public/assets/CREDITS.md`.

## Code
- `src/main.js`: the renderer, cameras, user interface, labels and night mode.
- `src/structure.js`: everything built from the plan file:
  - walls, door gaps, lintels, windows and doors;
  - slabs with the open-to-below areas cut out;
  - the stair, railings, roof, parapet and the stair room.
- `src/fixtures.js`: the built-ins the drawings show: wardrobes, the seat steps, the pool, the entrance steps,
  the pebble court, the indoor garden and the planter.
- `src/furniture.js`: the furniture.
- `src/env.js`: the sky, the sun, the road and the compound.
- `src/walk.js`: walking: the controls, the walls that stop you, the stair, the map.
- `src/baked.js`: the detailed model in Walk: loading, the stored light in the shader, the live sun, the camera
  settings per room.
- `src/materials.js`, `src/geom.js`: materials and geometry helpers.

The first model is in this repository's history (the commits before November 2026).
