# Sri Afsar Residence: interactive 3D

A walk-through 3D model of the G+1 house on the 64' x 40' plot in Chitradurga. It is rebuilt (November 2026) from the
architect's approved plans, "GF PLAN OPT 01" and "FF PLAN OPT 01" (Vinay Consultancy), replacing the first model.

![front](plan/checks/view-front.jpg)

> **Film and new interior look (paused 30 Nov 2026):** the Blender scene, the beige + sage restyle, the reference
> study and the next steps are on the `blender` branch: start with [`HANDOFF.md`](HANDOFF.md).

## What you can do
- **Whole house / Ground / First:** the whole house, or one floor at a time with the walls cut at about 8 ft
  (a dollhouse view).
- **3D / Plan / Walk:**
  - **3D:** orbit around the house.
  - **Plan:** a top view like the drawing, with every room's size.
  - **Walk:** go through at eye height and use the stair.
    - Computer: W A S D or the arrow keys to move (Shift: faster), drag to look, F for free look with the mouse.
    - Phone: left thumb to move, drag with another finger to look.
    - Both: tap or click the floor to walk there; tap a room on the small map to jump to it; **Ground** and
      **First** switch floors; the room's name shows at the top left.
- **Labels, Roof, Furniture:** show or hide each. **Night:** the house lit at night.
- **HD:** soft shadows in corners. It is on by default on a computer and off on a phone.
- Click a floor to see that room's size and area.

Tested with a scripted walk: ground floor, up the stair (landing at 7'-6"), first floor, and back down, with no jumps.
The walk controls were also driven in a desktop browser and in a phone-sized touch browser (two fingers at once,
tap to walk, the map).
The screenshots were rendered in a software browser, so speed on a phone is still to be confirmed on a real phone.
On phones the corner shadows are off and the night view lights only the floors in view.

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
- `src/walk.js`: walking.
- `src/materials.js`, `src/geom.js`: materials and geometry helpers.

The first model is still on the `main` branch.
