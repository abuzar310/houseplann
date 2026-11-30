# Sri Afsar Residence: film redesign brief

Built from 9 public YouTube archviz films and home tours, studied frame by frame, 2026-11-30.
House: ground + first floor on a 64 x 40 ft plot in Chitradurga, road on the east. Double-height living room
with a two-storey front glass wall and teak fins, 5'-3" walkway over the living room (open on both sides),
U-shaped stair, island kitchen, master bedroom with walk-in wardrobe, sitting room with three built-in seat
steps, balcony over the porch. Owner's choice: **modern, wood + stone**.

The study was made in a cloud session on 2026-11-30 from 9 public YouTube films (IDs in section 2), downloaded at the
owner's request and studied frame by frame. **The videos, frames and contact sheets are not in this repository**
(they are other people's work). File names in `backticks` below (`study/...`, `shots/...`, `stills/...`, `hd/...`,
`sheets/...`) point to that study folder, which no longer exists; the numbers taken from it are written out here. To
look at a reference again, open the video on YouTube by its ID: youtube.com/watch?v=<ID>.

---

## 1. The five biggest changes our film needs

Compared with our storyboard (`../film/storyboard-1.jpg`, `../film/storyboard-2.jpg`):

1. **Light it like a real place.** Ours is flat ambient light with no shadows, and every window is blown white.
   The references use real sun + sky light, low sun raking across vertical fins (`shots/amjJ0A3gg5U/s08_0022.5s.jpg`),
   and warm 2700-3000 K practical lights that glow against cooler daylight (`stills/NErMeyBrYTE-maxres2.jpg`,
   `stills/VFdrOLwzA10-maxres1.jpg`). They end on a blue-hour exterior (`stills/9lUT_BkBP6A-maxres1.jpg`).
   Every window should show garden, trees or street (`stills/amjJ0A3gg5U-maxres1.jpg`).
2. **Materials at real scale.** Our teak grain is blown up so that knots read a hand-width wide, the stone texture
   is too large and flat, and the walls are lavender-grey. The references show fine, straight grain at its real size
   (`stills/kVDoOivVNQc-maxres3.jpg`, `stills/NErMeyBrYTE-maxres3.jpg`), stone with grazing light that shows
   its relief (`stills/9lUT_BkBP6A-maxres1.jpg`, the lit fin), and warm whites and greiges.
3. **Dress every room.** Ours has sparse furniture, no curtains, no rugs, no props and no false ceilings. Every
   reference room has floor-to-ceiling sheers + drapes, a large rug, 2-3 light sources, plants, books and ceramics,
   and a ceiling detail: cove, tray or wood (`stills/amjJ0A3gg5U-maxres2.jpg`, `stills/kVDoOivVNQc-maxresdefault.jpg`,
   `stills/VFdrOLwzA10-maxres1.jpg`).
4. **Camera: normal lens, eye height, straight verticals, slow and steady.** Ours uses an ultra-wide lens (about 16 mm
   look) with tilted, converging verticals (stair and walkway frames). The references shoot interiors at 24-28 mm
   from 1.1-1.5 m with level verticals. Measured on the full videos (section 1b): lateral moves run at a median
   **2.2 % of frame width per second** (p25-p75 1.4-3.2 %), push-ins at **4.2 % scale per second** (2.7-6.4 %), about
   **10-15 cm/s** at 24 mm and 3 m, and **three quarters of the moves (74 of 99) hold one speed from the first frame to
   the last** (no ease), 9 more nearly so.
   They add 50-85 mm shallow-focus details, two with a rack focus (`hd/amjJ0A3gg5U/s10_034.42s.jpg`,
   `hd/4SRDX6Rmr3o/s12_037.68s.jpg`).
5. **Edit: 2-4 short shots per room, cut on the bar.** Ours has 14 shots in 93 s (about 6.6 s each, one shot per room).
   The seven cinematic references have median shots of **2.0-4.2 s** (pooled median **3.40 s**, p25-p75 2.9-4.0 s over
   107 shots). Three cut on a strict grid locked to the music bar: NErMeyBrYTE every 2.00 s (1 bar at 120 bpm),
   kVDoOivVNQc every 3.04 s (1 bar at 79.5 bpm, almost our tempo), VFdrOLwzA10 every 3.43 s (a bar-length grid).
   Our track repeats every **3.00 s** (80 bpm, 1 bar), the grid our storyboard already cuts on (every 2 bars): cut every
   bar, giving about 30 shots, exactly the kVDoOivVNQc pattern. Grade warm and filmic, and keep titles minimal.

---

## 1b. From the full videos (2026-11-30)

Measured on the downloaded videos (`video/<id>.mp4`). Per-shot data: `study/<id>/shots_video.json` (start, length,
transitions, move, speeds, ease ratios); pooled numbers: `study/summary_video.json`; tempo: `study/<id>/music.json`.
One HD frame per shot: `hd/<id>/sNN_<time>.jpg`; first / middle / last frame of every shot with its move and speed:
`sheets/<id>-video.jpg`.

### What the tiles got wrong
| ID | Tiles said (shots, mean / median) | Full video (shots, mean / median, range) | Cadence and transitions |
|---|---|---|---|
| amjJ0A3gg5U | 15, 3.07 / 2.94 s | 13 + logo card, **3.40 / 3.37 s**, 2.47-5.06 s | free (3.2-3.7 s, two of 2.5 s); hard cuts (two with one blended frame); cut to black, logo fades in |
| NErMeyBrYTE | 18, 2.06 / 1.90 s | 17, **2.18 / 2.00 s**, 1.32-4.90 s | **every 2.00 s** (one 2.68 + 1.32 split); hard cuts, one through a single black frame |
| VFdrOLwzA10 | 28, 3.18 / 2.93 s | 26, **3.43 / 3.43 s**, 3.08-3.65 s | **every 3.43 s** (CV 0.03); hard cuts; one fade to black 0.3 s at 10.1 s |
| kVDoOivVNQc | 20, 3.30 / 2.96 s | 16 + credits, **3.73 / 3.07 s**, 2.76-6.08 s | **every 3.04 s**, three shots of 2 bars (6.0 s); 11 cuts + **4 dips to black** between sections |
| ydmzcQ-ZrVM | 20, 4.10 / 3.91 s | 18, **4.43 / 4.17 s**, 2.85-7.81 s | free; hard cuts; twice "cut to black + 0.45 s fade-up" to open a section |
| 4SRDX6Rmr3o | 12, 3.33 / 3.33 s | 12, **3.33 / 2.87 s**, 1.10-5.88 s | free; 8 cuts + **3 foreground wipes** (blurred leaves cross the lens, 0.13-0.32 s) |
| 9lUT_BkBP6A | 6, 4.17 / 3.85 s | 5 + logo card, **4.06 / 4.03 s** | **every 4.03 s**; hard cuts; cut to logo card |
| M-STIsj51aA | ≥106, ≤5.8 / ≤4.9 s | **≥47, ≤12.9 / ≤11.0 s**, p10-p90 6-22 s | long walk-throughs; 36 cuts, 9 dips to black, 3 title cards |
| 2WLd1zCVX9g | ≥112, ≤7.2 / ≤5.0 s | **≥50, ≤16.2 / ≤10.9 s**, p10-p90 5-34 s | long walk-throughs; **44 dips to black** (~0.45 s down, ~0.4 s black, ~0.35 s up; `study/2WLd1zCVX9g/detail.jpg`) |

- The "nearly every 5 s sample is a new shot" reading of the two Indian tours was wrong: they are long continuous
  walk-throughs whose view changes a lot in 5 s (`study/M-STIsj51aA/tl_120.jpg`, frames every 0.5 s, 120-180 s; the
  room change at 127.5-128.0 s is one fast move through the doorway, `study/M-STIsj51aA/check_127.jpg`). The tour counts
  are lower bounds: only samples were checked by eye, and a cut between two similar views of one room can hide in fast
  motion.
- Camera speeds from the tiles were a floor, as feared: real lateral speeds are ~1.5x and push-ins ~2x the tile numbers
  (table below). "Ease in and out over 0.5 s" in the old camera rules was never measured, and is wrong for these films.
- "No orbits": four slow arcs on details exist (`hd/VFdrOLwzA10/s22_073.73s.jpg`, `hd/kVDoOivVNQc/s07_025.60s.jpg`,
  `hd/ydmzcQ-ZrVM/s07_025.58s.jpg`, `hd/4SRDX6Rmr3o/s10_029.93s.jpg`; labels from opposing foreground/background flow,
  low confidence).
- "Keep the direction of lateral moves continuous across a cut": not what the references do. Of 15 pairs of consecutive
  lateral shots, 7 keep the direction and 8 reverse it. What they do keep is an alternation: push, lateral, push, lateral
  (23 of 100 cuts join two pushes; the rest change move type).

### Camera motion, pooled over the seven cinematic films (101 full-frame shots)
| Move | Share | Speed p25 / median / p75 (p90) | Over one 3.0 s shot (median) |
|---|---|---|---|
| Lateral (truck; a few pans and arcs) | 44 % | **1.4 / 2.2 / 3.2 % of frame width per s** (4.4) | 7 % of frame width (p75 10 %, p90 16 %) |
| Push-in (dolly in) | 38 % | **2.7 / 4.2 / 6.4 % scale per s** (8.0) | 14 % larger (p75 20 %) |
| Pull-out (dolly out) | 10 % | 1.8 / 3.3 / 4.1 % scale per s | 10 % smaller |
| Vertical (crane / pedestal) | 7 % | 1.0 / 1.5 / 2.3 % of frame width per s | 4.5 % of frame width |
| Static | 2 % | – | – |

- **Speed profile: constant.** 74 of 99 moving shots hold one speed from the first frame to the last and are cut
  mid-move: the speed over the first and the last 0.3 s is 0.75-1.6x the middle-half speed at both ends (median ratio
  1.00; p25-p75 0.92-1.07 at the start, 0.91-1.04 at the end; e.g. `hd/amjJ0A3gg5U/s09_031.12s.jpg`, truck right at
  5.6 %/s, ratios 1.17 / 1.06). 9 more are near-constant (one end at 0.5-0.75x or too short to measure). 16 ease or
  change speed, mostly the last shot of a film or a section (`hd/ydmzcQ-ZrVM/s18_075.63s.jpg`,
  `hd/VFdrOLwzA10/s25_084.03s.jpg`, `hd/4SRDX6Rmr3o/s12_037.68s.jpg`). One deliberate
  speed ramp: NErMeyBrYTE s02 accelerates about tenfold in its last 0.4 s and cuts mid-whip (`hd/NErMeyBrYTE/s02_003.42s.jpg`).
  The two Indian tours are the opposite: 35 of 44 (M-STIsj51aA) and 26 of 48 (2WLd1zCVX9g) moves ease in from rest.
- **Per film** (median lateral %W/s · push %/s): amjJ0A3gg5U 3.2 · 4.0; NErMeyBrYTE 2.0 · 6.1; VFdrOLwzA10 1.6 · 3.1;
  kVDoOivVNQc 1.4 · 2.2; ydmzcQ-ZrVM 2.9 · 5.7; 4SRDX6Rmr3o 1.4 · 2.9; 9lUT_BkBP6A 1.7 · 1.9 (exteriors slowest).
- **Mixed moves:** a third of the pushes also drift sideways or rise (e.g. `hd/amjJ0A3gg5U/s07_024.50s.jpg`, push 4.0 %/s
  + left 1.4 %/s + up 1.1 %/s down the corridor). Roll stays under 1°/s on eye-level shots; the overhead details
  turn slowly about the vertical axis, 4-7°/s (`hd/amjJ0A3gg5U/s10_034.42s.jpg` 3.9°/s, `hd/VFdrOLwzA10/s19_063.43s.jpg`
  6.9°/s, `hd/VFdrOLwzA10/s22_073.73s.jpg` 4.9°/s).
- **Rack focus**, both on 85 mm-looking details, both during a slow lateral move: amjJ0A3gg5U s10 (32.8-36.0 s), leaf
  → side table and book; 4SRDX6Rmr3o s12 (35.4-40.0 s), wet leaf → house, the pull itself taking about 1.2 s
  (36.6-37.8 s). Frames: `study/amjJ0A3gg5U/rackfocus_first_last.jpg`, `study/4SRDX6Rmr3o/rackfocus_4frames.jpg`
  (35.5, 36.6, 37.8, 39.9 s). Many other details hold one focus plane with very shallow depth (`hd/VFdrOLwzA10/s21_070.27s.jpg`).
- **In-shot events instead of cuts:** ydmzcQ-ZrVM's last shot turns from day to dusk with the lamps coming on during a
  7.8 s pull-out (`hd/ydmzcQ-ZrVM/s18_075.63s.jpg`); NErMeyBrYTE ends by pushing into the TV, whose screen carries the logo
  (`hd/NErMeyBrYTE/s17_034.58s.jpg`); VFdrOLwzA10's credit "a short film by ..." fades in on a static shot
  (`hd/VFdrOLwzA10/s02_005.23s.jpg`).
- **Split screens:** kVDoOivVNQc s12 is a two-panel diptych and s13-s15 are narrow portrait panels on black
  (`hd/kVDoOivVNQc/s13_047.08s.jpg`); ydmzcQ-ZrVM s05 and s07 are diptychs (`hd/ydmzcQ-ZrVM/s05_017.58s.jpg`). Optional.

### Transitions
- Inside a section: **hard cuts** (89 of the 104 transitions in the seven films).
- Between sections: **dip to black** (kVDoOivVNQc: down ~0.35 s, up ~0.45 s, sometimes 0.3 s of black between;
  `study/kVDoOivVNQc/detail.jpg`) or **cut to black + 0.45 s fade-up** (ydmzcQ-ZrVM at 39.0 and 57.5 s,
  `study/ydmzcQ-ZrVM/detail.jpg`).
- Exterior: **foreground wipe**: a defocused leaf or branch crosses the lens and the cut hides under it
  (4SRDX6Rmr3o at 18.8, 23.4, 29.1 s; `study/4SRDX6Rmr3o/detail.jpg`).
- Opening: fade from black in 3 of 7 (VFdrOLwzA10 1.9 s, kVDoOivVNQc 0.8 s black + 0.7 s, ydmzcQ-ZrVM 0.55 s);
  amjJ0A3gg5U starts after 3 black frames and fades its title in over the first shot; three start hard.
- Ending: cut to a logo card on black (amjJ0A3gg5U 1.7 s, 9lUT_BkBP6A 4.2 s); fade to black (VFdrOLwzA10 1.8 s,
  ydmzcQ-ZrVM 0.77 s, kVDoOivVNQc 0.55 s then 6 s of credits); NErMeyBrYTE fades down 1.1 s onto its logo frame and holds
  1.5 s; 4SRDX6Rmr3o ends hard.
- No dissolves between shots in any of the seven films (only two cuts carry a single blended frame), and no wipes
  other than the foreground ones.

### Music and cuts
| ID | Tempo (tracked) | Cut grid | Cuts on the beat? |
|---|---|---|---|
| NErMeyBrYTE | 120 bpm (strong pulse; onset period 2.00 s) | 4 beats = **1 bar** | **yes**: phase error 0.10 beat vs 0.25 by chance; 88 % of cuts within 80 ms of an onset (75 % when shifted) |
| kVDoOivVNQc | 79.5 bpm (beat 0.755 s) | 4 beats = **1 bar**, three 2-bar shots | **yes**: phase error 0.11 vs 0.25 |
| VFdrOLwzA10 | 140 bpm (strongest onset period 3.43 s) | 8 beats (3.43 s) | locked to the bar length; phase vs the tracked beat not significant (0.31 vs 0.25) |
| 9lUT_BkBP6A | 115 bpm | fixed 4.03 s (2 bars would be 4.18 s) | no: a fixed grid that drifts against the music |
| amjJ0A3gg5U | ~105 bpm, weak (ambient) | none | weak (0.21 vs 0.25) |
| ydmzcQ-ZrVM | ~92 bpm, weak | none | no (0.23 vs 0.25) |
| 4SRDX6Rmr3o | ~97 bpm | none | no (0.29 vs 0.25) |

### The spec our film copies
Our track: 80 bpm, 1 bar = 3.00 s (section 8), so the model is kVDoOivVNQc (79.5 bpm, 1 bar = 3.02 s).
1. **Shot length:** 1 bar (3.00 s) as the rule; 2 bars (6.00 s) for at most three heroes (opening exterior, living
   wide, finale), as kVDoOivVNQc does. Shots shorter than 2 s appear only in 4SRDX6Rmr3o (two of 1.1-1.3 s), so keep
   the two ½-bar inserts of section 9 as the only short ones, or make them 1 bar.
2. **Cut timing:** on the bar line, within ±1 frame. The references show no consistent lead or lag: median cut minus
   tracked beat is −122 ms (VFdrOLwzA10), −64 ms (NErMeyBrYTE), −56 ms (amjJ0A3gg5U), +13 ms (9lUT_BkBP6A) and +155 ms
   (kVDoOivVNQc, wide spread), which is within beat-tracker error. Check the first cuts by ear.
3. **Speed:** constant velocity for the whole shot (Blender: LINEAR keyframe interpolation, or a path with linear
   evaluation), and render 0.5 s of handle on both ends so the move is already running at the cut and still running when
   it ends. Targets per 3.00 s shot:
   - truck / lateral: **6-7 % of frame width** (range 4-10 %), i.e. 2.2 %/s;
   - push-in: **12-14 % magnification** (range 8-20 %), i.e. move the camera ~11 % of its distance to the subject
     (4.2 %/s); pull-out about 10 %;
   - crane: 3-5 % of frame width;
   - pan (only where there is no parallax to show): ≤ 3°/s at 24 mm.
   In metres: lateral v ≈ s × Z × 36 / f (s = fraction of width per second, Z = distance to the subject, f = focal length
   in mm, full frame); push v ≈ z × Z (z = scale fraction per second).

   | Lens | Subject distance | Truck at 2.2 %/s | Push at 4.2 %/s |
   |---|---|---|---|
   | 24 mm | 3 m (interior wide) | 10 cm/s (p25-p75 6-14) | 13 cm/s (p25-p75 8-19) |
   | 35 mm | 15 m (front of the house) | 34 cm/s | 63 cm/s (use the low end, 2 %/s: ~30 cm/s, as 9lUT_BkBP6A's 1.9 %/s) |
   | 85 mm | 1 m (detail) | 1 cm/s | 4 cm/s |
4. **Ease only at the ends of the film:** the first shot may ease in from the fade, and the last shot of the film (or of
   a section before a dip to black) eases out over its last ~1 s (`hd/ydmzcQ-ZrVM/s18_075.63s.jpg`). Everything else is
   linear.
5. **Move types per room** (what the references do):
   - Living / double height: push-in or truck right/left, alternating (amjJ0A3gg5U s08-s11: push 4.6 %/s, truck 5.6,
     2.4, 4.1 %/s; `hd/amjJ0A3gg5U/s09_031.12s.jpg`); NErMeyBrYTE is almost all slow pushes (10 of 17).
   - Kitchen: lateral along the counter (amjJ0A3gg5U s02 2.0 %/s, s04 3.1 %/s, `hd/amjJ0A3gg5U/s04_014.03s.jpg`), push
     on the lit back wall (s03 6.8 %/s), crane up past the counter (s05 2.7 %/s, `hd/amjJ0A3gg5U/s05_017.52s.jpg`).
   - Bedroom: slow trucks, 0.4-1.4 %/s (VFdrOLwzA10 s08, s10, s11; kVDoOivVNQc s11 `hd/kVDoOivVNQc/s11_040.88s.jpg`),
     detail pushes on bedside lamps.
   - Bath / dressing: pushes with a drift, an arc on the tub, one pan (VFdrOLwzA10 s16-s26).
   - Exterior: crane up on the facade (9lUT_BkBP6A s01, 2.0 %/s, `hd/9lUT_BkBP6A/s01_002.00s.jpg`), truck along the front
     (s02, 1.7 %/s), slow pull-outs to end (s04-s05, 1.3 %/s); low push or truck through foliage with a foreground wipe
     and a rack focus (4SRDX6Rmr3o).
   - Corridor / threshold: push + slight rise + drift (`hd/amjJ0A3gg5U/s07_024.50s.jpg`).
6. **Order:** alternate move types from cut to cut (push → lateral → push ...); don't force the lateral direction to
   continue.
7. **Transitions:** hard cuts inside a section; a dip to black (down 0.35 s, up 0.45 s) between floors / exterior →
   interior; foreground wipe only in the exterior garden; fade in from black at the start (about 1 s) and end on the
   blue-hour shot easing out, then the title card on black (2-4 s).
8. **Details:** at least one rack focus (≈1.2 s pull during a slow 1 %/s lateral move) and one overhead detail that
   rotates slowly (≤ 4°/s).

---

## 2. Reference study

Shot numbers refer to `shots/<id>/sNN_<start>s.jpg`. Grade numbers are means over the HD stills: luma Y (0-255),
warmth b* (Lab, + = yellow/warm), HSV saturation %. From `stills/colour.json`.

Shot counts, lengths and moves below are from the full videos (section 1b; tile values in brackets). Moves: lateral =
truck/pan/arc, push/pull = dolly in/out, vertical = crane/pedestal; split-screen shots not counted.

| ID | Film | Length | Video | Shots | Mean / median shot | Moves (full video) |
|---|---|---|---|---|---|---|
| amjJ0A3gg5U | UE5 architectural cinematic, interior (studio "hrust") | 46 s | 720p60 | 13 + card (15) | **3.40 / 3.37 s** (3.07 / 2.94) | lateral 6, push 5, pull 1, crane 1 |
| NErMeyBrYTE | Modern Living in Motion (MICASA), UE5 | 37 s | 720p60 | 17 (18) | **2.18 / 2.00 s** (2.06 / 1.90) | push 10, lateral 4, pull 3 |
| VFdrOLwzA10 | D5 Render short film (bedroom, bath, living) | 89 s | 720p30 | 26 (28) | **3.43 / 3.43 s** (3.18 / 2.93) | lateral 15, push 6, pull 2, crane 2, static 1 |
| kVDoOivVNQc | Residence in Andernach, Germany (ALL RENDER) | 66 s | 720p25 | 16 + credits (20) | **3.73 / 3.07 s** (3.30 / 2.96) | lateral 9, push 3 (+4 split-screen) |
| ydmzcQ-ZrVM | Paris Apartment, UE5 | 82 s | 720p60 | 18 (20) | **4.43 / 4.17 s** (4.10 / 3.91) | push 9, lateral 4, pull 2, crane 1 (+2 split-screen) |
| 4SRDX6Rmr3o | UE5 exterior: house in a tropical forest | 40 s | 720p60, 2.2:1 bars | 12 (12) | **3.33 / 2.87 s** (3.33 / 3.33) | lateral 5, push 4, crane 2, static 1 |
| 9lUT_BkBP6A | D5 exterior, C.L. House (YEDIKULE) | 25 s | 720p30 | 5 + card (6) | **4.06 / 4.03 s** (4.17 / 3.85) | pull 2, crane 1, lateral 1, push 1 |
| M-STIsj51aA | Indian 26x30 home design tour (3D Homes) | 611 s | 480p30 | ≥47 (≥106) | **≤12.9 / ≤11.0 s** (≤5.8 / ≤4.9) | lateral 19, crane 10, pull 8, push 7, static 3; mostly eased |
| 2WLd1zCVX9g | Modern 2-storey 12x15 m house tour | 810 s | 480p25 | ≥50 (≥112) | **≤16.2 / ≤10.9 s** (≤7.2 / ≤5.0) | lateral 28, push 11, pull 5, crane 4, static 2; dips to black |

| ID | Camera height (est.) | Lens (FF equiv., est.) | Depth of field | Time of day / light | Grade (Y / b* / sat) | Titles |
|---|---|---|---|---|---|---|
| amjJ0A3gg5U | 1.1-1.4 m wides; 0.6-0.9 m details looking down 45° | 24-28 mm wides; 85-100 mm details | wides deep; details very shallow (`stills/amjJ0A3gg5U-maxres3.jpg`) | day, low sun shafts through fins (`s08`), garden outside | ~100 / **+15** / 39: warm, soft contrast | "hrust" bold geometric sans + a small subtitle line: lower-left on the first shot (`tiles/amjJ0A3gg5U/t0000979.jpg`), centred white on black at the end (`s15`) |
| NErMeyBrYTE | 1.4-1.6 m | 20-24 mm | mostly deep; sofa close-ups soft behind (`s09`) | overcast day outside, all practicals on | ~82 / +9 / 33: dark, moody, brown | logo shown on the TV screen in the scene (`s17`), cover in thin spaced caps (`stills/NErMeyBrYTE-maxresdefault.jpg`) |
| VFdrOLwzA10 | low, 0.6-1.0 m | 24 mm wides; 50-100 mm macros | many macros with very shallow focus (`s05`, `s10`, `s14`, `s22`, `s23`) | bright day through sheers + coves on | ~127 / +3 / 16: neutral, clean | tiny "a short film by ..." centred over a table (`s03`, `s04`); cover "D5 RENDER \| SHORT FILM", bold + thin caps with a vertical rule (`stills/VFdrOLwzA10-maxresdefault.jpg`) |
| kVDoOivVNQc | 1.2-1.4 m | 24-28 mm | deep; a split-screen diptych (`s13`, `stills/kVDoOivVNQc-maxres3.jpg`); narrow portrait panels on black (`s14`-`s16`) | bright day, windows nearly white | ~129 / +10 / 25 | end cards "Project Name / VILLA VICTORIA", "Animation By ALL RENDER": small caps on black (`s19`, `s20`). Uses stock footage of people (`stills/kVDoOivVNQc-maxres2.jpg`): don't copy |
| ydmzcQ-ZrVM | 1.3-1.5 m, centred one-point frames | 24-28 mm | deep; diptychs (`s06`, `s08`) | soft overcast; last shot turns from day to dusk with lamps on (`s19`) | ~134 / +7 / **16**: near-monochrome greige | none in-film |
| 4SRDX6Rmr3o | low, 0.3-1.0 m, looking up | 50-135 mm, through foliage | rack focus from foreground leaves (`stills/4SRDX6Rmr3o-maxresdefault.jpg`, `s12`) | overcast tropical day | ~121 / +4 / 32, green a* -8 to -13; **~2.2:1 letterbox** | none |
| 9lUT_BkBP6A | 1.5-1.8 m at road level | 28-35 mm | deep | **blue hour**: pastel sky, warm soffits and bollards | ~102 / -3.5 / 32: cool sky, warm lights | logo end card on black (`s06`) |
| M-STIsj51aA | 1.5-1.7 m + drone | ~16-20 mm | none | flat midday sun | ~147 / ~0 / 24: bright, flat | glowing lens-flare section titles, dimension stickers, subscribe buttons (`stills/M-STIsj51aA-maxres2.jpg`) |
| 2WLd1zCVX9g | 1.5-1.7 m + top-down drone | ~18-22 mm | none | clear midday sun, blue sky | ~126 / **-5** / 31: cool | "EXTERIOR DESIGN" gold bars, "GYMROOM (13 sqm)" lower-left (`stills/2WLd1zCVX9g-maxres3.jpg`) |

**What the seven cinematic films share (and the two Indian tours don't):**
- Short shots (pooled median 3.40 s, p25-p75 2.9-4.0 s) and, in three films, a strict grid locked to the music bar:
  NErMeyBrYTE every 2.00 s (120 bpm), kVDoOivVNQc every 3.04 s (79.5 bpm), VFdrOLwzA10 every 3.43 s; 9lUT_BkBP6A uses a
  fixed 4.03 s grid. amjJ0A3gg5U (3.2-3.7 s), ydmzcQ-ZrVM (2.9-7.8 s) and 4SRDX6Rmr3o (1.1-5.9 s) cut freely
  (section 1b, "Music and cuts").
- Slow, steady moves. Over 99 moving shots: lateral median **2.2 % of frame width per second** (p75 3.2 %), push-in
  **4.2 % scale per second** (p75 6.4 %): a truck or dolly of about **10-15 cm/s** at 24 mm and 3 m. 74 of 99 moves
  hold one speed through the whole shot and are cut mid-move. A few slow arcs on details (section 1b); NErMeyBrYTE has the
  fastest pushes (6.1 %/s median) in its 2 s shots, still well under walking pace.
- Straight verticals in every interior wide.
- One room = a wide, then a medium, then a shallow-focus detail.
- Real practical lights plus daylight, and warm grades (b* +3 to +15).
- Few titles, small, only at the start and end.
- The Indian tours are the opposite: flat sun, ultra-wide lens, glossy floors, saturated laminate, stickers. They
  are what our audience is used to; the cinematic films are what to beat them with. Useful local cues from them:
  a fluted wood accent wall and a wardrobe ledge with a profile light (`stills/M-STIsj51aA-maxres2.jpg`), and a
  wooden soffit with downlights plus up/down wall lights on the front (`stills/2WLd1zCVX9g-maxres1.jpg`).

---

## 3. Global look

### Light and time of day
- **Sun angles in Chitradurga** (14.23° N, 76.40° E, computed): on 15 Jan at 08:00 the sun is at **14° elevation,
  azimuth 117°** (ESE). At 08:30 it is 21° / 120°. On 20 Mar at 08:00 it is 21° / 96°. In the evening it sets at about
  245° (Jan) to 268° (Mar), **behind the house** seen from the road.
- So: the **morning** front is lit directly, low and warm, from behind the camera's left (south-east) when you
  stand on the road looking west. The teak fins throw long diagonal shadows across the glass to the right, and the same
  sun pours stripes of fin shadow across the living-room floor inside. That is the film's signature image
  (compare `shots/amjJ0A3gg5U/s08_0022.5s.jpg`).
- At **dusk** the front is in shade with the bright western sky behind the roofline, which is exactly the 9lUT_BkBP6A look
  (`stills/9lUT_BkBP6A-maxresdefault.jpg`). Shoot 20-30 min after sunset. Sky measured at about `#E6E5E8` high and
  pinkish `#DFD5DC` near the horizon (`stills/9lUT_BkBP6A-maxres2.jpg`). Interior and soffit lights at 2700-3000 K.
  Expose so the sky sits about 1 stop above the facade.
- Interiors: daylight from the glass + practical lights always on (coves, under-cabinet, step lights, lamps).
  White balance the camera at about 4500-5000 K, so 3000 K lights read amber and daylight reads neutral-warm
  (`stills/VFdrOLwzA10-maxres1.jpg`, `stills/NErMeyBrYTE-maxres2.jpg`).
- Windows must show something: a garden, frangipani, areca palms, the neighbour's wall and sky, slightly
  overexposed but readable (`stills/amjJ0A3gg5U-maxres1.jpg`, `stills/amjJ0A3gg5U-maxres2.jpg`).

### Material rules (all rooms)
- **Teak**: golden-brown heartwood with fine, mostly straight grain. Suggested base colour `#9A6A3E` (lighter
  sapwood streaks `#B8895A`), satin, roughness 0.45-0.55. Grain repeat at real size: one plank 100-150 mm wide,
  no knot larger than about 15 mm, and no visible tiling. Veneer panels need book-matched or straight-grain texture.
  Compare `stills/kVDoOivVNQc-maxres3.jpg` (oak veneer at real scale, observed `#907E5E`) and
  `stills/NErMeyBrYTE-maxres3.jpg` (walnut wall, observed `#1C1713` in shade).
- **Stone cladding** (dry-stack ledgestone, warm grey-brown): base `#8F8473`. Stones 40-120 mm high by 250-600 mm
  long, with a real displacement or normal map. Always light it with a grazing LED line or low sun so the relief shows
  (`stills/9lUT_BkBP6A-maxres1.jpg`: the lit stone fin reads `#877359`, the shaded pier `#4B5354`).
- **Stone surfaces** (island top, coffee tables, steps): honed, not glossy. Roughness 0.35-0.5, 30-50 mm visible
  edge. Observed `#767266` on the amjJ0A3gg5U island and `#796F66` on the NErMeyBrYTE tables. Suggested base `#8E887A` (grey-beige granite/quartz).
- **Floors** (stone/vitrified): large format 800x1600 or 1200x2400, honed beige marble look. Base `#D8CCBA`,
  roughness 0.25-0.35 (soft reflections, not mirror). Wood floors where noted: oak or teak, observed `#9E866E`
  herringbone (`stills/kVDoOivVNQc-maxresdefault.jpg`) and `#523D2C` dark oak (`stills/NErMeyBrYTE-maxres2.jpg`).
- **Paint**: warm white `#ECE6DA` (main walls); greige `#D6CFC2` (bedrooms, observed `#C1C0BB` in
  `stills/ydmzcQ-ZrVM-maxres1.jpg`); ceiling white `#F2EEE6`. No lavender or blue-grey anywhere.
- **Metals**: black powder-coat for window frames, rails and track lights; brushed bronze or copper for taps and pendant
  accents (`stills/amjJ0A3gg5U-maxres1.jpg` copper pendant and bronze tap; `stills/VFdrOLwzA10-maxres3.jpg`).
- **Fabrics**: linen sheers `#E9E1D3` (observed `#C3AD8F` in sun, `stills/amjJ0A3gg5U-maxres2.jpg`). Drapes in taupe
  `#6B5A48` (observed `#412E1E`, `stills/kVDoOivVNQc-maxresdefault.jpg`). Bouclé `#CFC3B0` (observed `#A59076`).
  Wool rug `#DDD3BE` (observed `#D4CAB0`). One deep accent per room: navy `#1E252C` (observed, amjJ0A3gg5U armchair),
  cognac leather `#8A4B2A`, or olive velvet `#5E6A45` (`stills/ydmzcQ-ZrVM-maxres3.jpg`).

---

## 4. Room by room

Each room lists what to build, then its shots. Shot length is in bars: 1 bar = 3.00 s on our track (80 bpm).

### 4.1 Exterior front (opening and ending)
- **Facade**: warm-white textured paint `#ECE6DA`; dry-stack stone cladding as above on the solid parts. Two-storey
  glass with **teak fins** (keep the drawing's fin sizes and spacing); black frames. The fins' end grain and sides
  must catch the low sun. Planter ledge over the living-room glass with trailing plants. A front composition with
  tall stone/teak verticals flanking the entry, like `stills/9lUT_BkBP6A-maxres3.jpg`.
- **Porch and balcony soffit**: teak or wood-look slats with 2700 K downlights at about 1 m spacing (`stills/2WLd1zCVX9g-maxres1.jpg`,
  `stills/9lUT_BkBP6A-maxres1.jpg`).
- **Wall lights**: up/down cylinders at 3000 K on the gate piers and beside the door (`stills/2WLd1zCVX9g-maxresdefault.jpg`).
  Globe bollards (about 600 mm) on stone piers at the gate (`stills/9lUT_BkBP6A-maxres1.jpg`). A linear grazing LED at the
  foot or top of the stone walls. Uplights on the trees.
- **Gate and compound wall**: stone-clad piers + horizontal teak-look battens on a black frame. A blank, neutral house
  name plate.
- **Landscaping** (palms, dark foliage, paving and globe bollards are in `stills/9lUT_BkBP6A-maxres1.jpg`; the frangipani,
  bougainvillea and paving colour are **proposals** suited to Chitradurga): one frangipani (plumeria) tree near the gate; areca or foxtail palms against the stone; low mondo or
  zoysia grass strips between granite paving slabs (`#8C8A84`, flamed). Planter boxes with bougainvillea on the compound
  wall. Dark-green foliage silhouettes framing the edges at dusk (`stills/9lUT_BkBP6A-maxresdefault.jpg`).
- **Car**: one dark sedan or SUV (black or dark-grey metallic) parked in the porch, angled 15-20° to the road, blank
  plate (`stills/9lUT_BkBP6A-maxres3.jpg`, `stills/4SRDX6Rmr3o-maxres1.jpg`). Clean reflections of the house in the paint.
- **Shots**: (a) **Morning hero**, 2 bars: across the road, camera 0.6-1.0 m, 35 mm, frontal, straight verticals,
  very slow push; the title comes up. (b) Fins detail, 1 bar: 85 mm lateral truck along the fins with sun on their edges.
  (c) Stone + wall light, 1 bar: 85 mm rack focus from a frangipani leaf to the stone (like `stills/4SRDX6Rmr3o-maxresdefault.jpg`).
  (d) Gate/porch with the car, 1 bar: 35 mm, 1.5 m, slow lateral. (e) **Blue-hour finale**, 2 bars: road level,
  1.6 m, 35 mm, frontal symmetric, near-static push (`stills/9lUT_BkBP6A-maxresdefault.jpg`).

### 4.2 Living room, double height, with front glass
- **Walls**: warm white `#ECE6DA`. **TV/feature wall in fluted teak** (vertical flutes about 25 mm wide), lit by a
  3000 K cove or linear LED from above so the flutes cast fine shadows (`stills/NErMeyBrYTE-maxres3.jpg`,
  `shots/VFdrOLwzA10/s05_0010.8s.jpg`). Side wall of the double height: **stone cladding** with a grazing LED line
  along the top.
- **Ceiling**: the underside of the 5'-3" walkway clad in teak slats with a recessed 3000 K linear profile light;
  the main double-height ceiling warm white. One **statement pendant** on a long drop in the void: a sculptural cluster
  or a ring chandelier at 2700 K, hanging to about 3.5 m above the floor (`stills/NErMeyBrYTE-maxres2.jpg` leaf cluster,
  `stills/ydmzcQ-ZrVM-maxresdefault.jpg` linear chandelier). Perimeter cove 3000 K under the walkway soffit. 7 W
  recessed spots at 3000 K, 24° beam, on about a 1.2 m grid in the low parts.
- **Floor**: honed beige stone `#D8CCBA` + a large wool rug `#DDD3BE` (about 3 x 4 m).
- **Curtains**: floor-to-ceiling linen sheers on the two-storey glass on a ceiling track, plus taupe drapes stacked at
  the sides (`stills/amjJ0A3gg5U-maxres2.jpg`, `stills/kVDoOivVNQc-maxresdefault.jpg`). Sheers half-drawn so the fins and
  the sun stripes still show.
- **Furniture**: low modular sofa in oatmeal bouclé; one dark accent armchair (navy or cognac leather); round low
  coffee tables in teak and honed stone at two heights; a black arc floor lamp; a low teak console under the TV
  (floating, with a 2700 K LED strip under it, `shots/VFdrOLwzA10/s06_0013.7s.jpg`).
- **Plants and props**: a 2.5 m olive or fiddle-leaf fig in a stone planter by the glass (`stills/kVDoOivVNQc-maxresdefault.jpg`);
  philodendron on a side table (`stills/amjJ0A3gg5U-maxres3.jpg`); books, ceramic bowl, knit throw, one large
  abstract artwork in warm neutrals (`stills/ydmzcQ-ZrVM-maxres1.jpg`).
- **Shots**: (a) Threshold, 1 bar: from the open main door into the double height, 24 mm, 1.4 m, slow push.
  (b) **Wide with sun stripes**, 2 bars: corner view, 24 mm, 1.3 m, slow lateral truck; fin shadows across floor and
  sofa (`shots/amjJ0A3gg5U/s08_0022.5s.jpg`, `shots/amjJ0A3gg5U/s10_0029.4s.jpg`). (c) Rise, 1 bar: slow crane up
  from sofa height to reveal the walkway and pendant; the only allowed tilt, kept under 10°. (d) Detail, 1 bar:
  coffee table, book, plant at 85 mm, shallow focus (`stills/amjJ0A3gg5U-maxres3.jpg`). (e) Fluted teak wall, 1 bar:
  50 mm lateral along the flutes.

### 4.3 Dining + island kitchen
- **Island**: honed grey-beige stone top `#8E887A`, 40-50 mm edge, optional waterfall end; island front in dark teak or
  walnut veneer `#4A3527` (`stills/amjJ0A3gg5U-maxres1.jpg`: observed top `#767266`, front `#210E07` in shadow).
  Brushed bronze tap; black undermount sink.
- **Tall units**: full-height teak or walnut veneer wall with handle-less doors and a built-in oven
  (`stills/amjJ0A3gg5U-maxres1.jpg`, lit walnut observed `#49372E`; `stills/NErMeyBrYTE-maxres3.jpg`).
  Wall units over the counter with a **2700 K under-cabinet LED strip** washing a stone or lime-plaster backsplash
  (`shots/amjJ0A3gg5U/s04_0008.8s.jpg`, `shots/amjJ0A3gg5U/s06_0015.7s.jpg`).
- **Ceiling**: a dropped panel over the kitchen in charcoal `#2B2B28` with black track spots (`stills/amjJ0A3gg5U-maxres1.jpg`,
  observed `#222419`), or warm white with a tray and a 3000 K cove over the dining table (`stills/NErMeyBrYTE-maxres2.jpg`).
- **Pendants**: 2 domes over the island (copper/black, 2700 K, 750 mm above the top). A linear pendant over the table.
- **Dining**: solid teak 6-seat table; upholstered chairs in sand `#CBBBA3` (or two in terracotta `#A65A3A`);
  a ceramic bowl of oranges or mangoes (`shots/kVDoOivVNQc/s10_0030.5s.jpg`); a jug of dried grasses or flowers.
- **Window**: full-height glass onto a garden or court with plants (`stills/amjJ0A3gg5U-maxres1.jpg`).
- **Shots**: (a) Dining wide, 1 bar: 28 mm, 1.3 m, slow push. (b) Island, 1 bar: 50 mm, 1.1 m (counter height),
  lateral along the stone top past the tap. (c) Under-cabinet light detail, ½ bar: 85 mm. (d) Kitchen to the
  garden glass, 1 bar: 28 mm, slow push toward the view (`stills/amjJ0A3gg5U-maxres1.jpg`).

### 4.4 Staircase (U-shaped) and walkway
- References: only the Indian tours show a stair, and plainly (`tiles/M-STIsj51aA/t0280862.jpg`, `tiles/M-STIsj51aA/t0290717.jpg`,
  `tiles/2WLd1zCVX9g/t0516809.jpg`). The design below is a **proposal**; its light follows the fins + low-sun reference
  (`shots/amjJ0A3gg5U/s08_0022.5s.jpg`).
- **Stair**: solid teak treads (40 mm, `#9A6A3E`) on a stone or warm-white stringer; recessed 2700 K step lights in
  the wall at every 2nd-3rd riser; 12 mm clear glass balustrade with a slim black or teak handrail, or a full-height
  screen of vertical teak battens that echoes the front fins (lit from below, throwing stripes on the wall).
  A tall plant at the landing.
- **Walkway**: teak floor, glass balustrades on both sides, linear profile light in the soffit underneath (see 4.2).
- **Shots**: (a) Stair look-up, 1 bar: from the bottom step, 24 mm, 0.8 m, slow crane up along the flight, verticals
  straight (not our current tilted frame). (b) Tread + step light detail, ½ bar: 85 mm. (c) **Walkway truck**,
  1 bar: 24 mm, 1.5 m, lateral along the walkway with the two-storey glass and fins beyond, sheers moving slightly.
  (d) Look-down, 1 bar: the one deliberate high angle, into the living room and rug from the walkway rail.

### 4.5 Master bedroom with walk-in wardrobe
- **Walls**: greige `#D6CFC2`; **headboard wall** full-height in teak veneer panels or flutes with an upholstered
  headboard in charcoal or sand (`stills/VFdrOLwzA10-maxres1.jpg`, `stills/kVDoOivVNQc-maxres3.jpg`).
- **Ceiling**: tray false ceiling with a 3000 K cove all round and 4 recessed spots (`stills/VFdrOLwzA10-maxres1.jpg`,
  `shots/VFdrOLwzA10/s12_0034.2s.jpg`). Bedside: globe lamps or small pendants at 2700 K (`shots/VFdrOLwzA10/s10_0027.4s.jpg`).
- **Floor**: engineered teak or oak `#9E866E` + a rug under the lower two-thirds of the bed.
- **Bed**: king, low platform; white and sand linen, a dark throw across the foot (`shots/VFdrOLwzA10/s09_0024.4s.jpg`);
  bedside tables in teak with rounded edges (`stills/kVDoOivVNQc-maxres3.jpg`).
- **Curtains**: sheers + blackout drapes, floor to ceiling.
- **Walk-in wardrobe**: fluted-glass or teak shutters, an internal 3000 K profile light on every shelf
  (`shots/VFdrOLwzA10/s17_0050.9s.jpg`, `stills/M-STIsj51aA-maxres2.jpg` ledge light), a bench, a full-length mirror.
- **Props**: one framed artwork over the bed, a book and a ceramic on the bedside, a plant by the window.
- **Shots**: (a) Wide, 1 bar: 24-28 mm, **1.0 m** (low, as `stills/VFdrOLwzA10-maxres1.jpg`), slow push.
  (b) Bedside lamp detail, 1 bar: 85 mm, shallow. (c) Wardrobe, 1 bar: 28 mm lateral past the lit shelves.

### 4.6 Sitting room with three built-in seat steps
- **Proposal: no reference shows seat steps.** The floating glow follows `shots/VFdrOLwzA10/s06_0013.7s.jpg`; the calm
  palette and props follow `stills/amjJ0A3gg5U-maxres2.jpg`.
- **Steps**: teak treads (`#9A6A3E`) on warm-white plastered risers, with oatmeal and terracotta seat cushions and
  bolsters; a **2700 K LED strip under each tread nosing** so the three steps float (`shots/VFdrOLwzA10/s06_0013.7s.jpg`
  shows the floating-unit glow).
- **Walls**: limewash or lime-plaster texture `#E3DACB`; one large artwork; a reading lamp.
- **Floor**: teak or stone + a round jute rug; low round teak table with books and a tea set; a floor plant.
- **Ceiling**: warm white with a 3000 K cove on the long side.
- **Shots**: (a) Wide, 1 bar: 24 mm, 1.0 m, slow lateral along the steps. (b) Detail, 1 bar: cushion, book and tea glass
  on a step at 85 mm, shallow focus.

### 4.7 Balcony over the porch
- References: balcony with planters and a glass railing over the porch (`stills/2WLd1zCVX9g-maxres1.jpg`); terrace garden
  with built-in seating and planters (`tiles/M-STIsj51aA/t0551870.jpg`, `tiles/M-STIsj51aA/t0561725.jpg`). The furniture
  and plant choice below is a **proposal**.
- **Deck**: teak-look WPC or teak boards `#8A5E3B`; glass railing with a black cap; stone-clad side wall with an
  up/down light at 3000 K.
- **Furniture**: two cane or teak loungers with sand cushions, a small side table; large planters with areca palm,
  bougainvillea and snake plant.
- **View**: the road and the neighbours' trees; the morning sun comes straight in (east).
- **Shots**: (a) 28 mm, 1.4 m, slow push toward the railing and the street, 1 bar. (b) 85 mm rack focus from a palm leaf
  in the foreground, 1 bar (`stills/4SRDX6Rmr3o-maxresdefault.jpg`).

### 4.8 Dollhouse cutaways (keep, they inform the owner)
- Keep our labelled roof-off views (`../film/stills/dollhouse-ff-a.png`, `../film/stills/dollhouse-gf-a.png`),
  but give them the new materials and lighting, a very slow push (about 2 % scale per second), 2 bars each.
  No reference film does this; the Indian tours show top-down plans (`stills/2WLd1zCVX9g-maxres2.jpg`).

---

## 5. Camera rules (for every shot)
- **Lens**: interiors 24-28 mm; exteriors 35 mm frontal; details 50-85 mm; telephoto 100-135 mm through foliage
  for exterior inserts. **Never wider than 20 mm.**
- **Height**: wides at 1.1-1.5 m; bedroom and sitting room at 1.0 m; details at 0.6-1.0 m, looking down 30-45°;
  one low exterior hero (0.6-1.0 m) and one high walkway look-down.
- **Verticals**: camera pitch 0° (use lens shift for height) except the living-room rise and the walkway look-down.
- **Speed** (measured, section 1b): lateral truck about **2.2 % of frame width per second** (keep within 1.4-3.2 %),
  push-in about **4.2 % scale per second** (2.7-6.4 %), pull-out about 3 %, crane about 1.5 %; pan at most 3°/s. At 24 mm
  and 3 m that is 10-15 cm/s. **Constant speed through the whole shot (linear keyframes), already moving at the cut**;
  ease only into the first shot and out of the last shot of the film or of a section. No walking-pace moves. Slow arcs
  are allowed on details only (≤ 1 %/s, overhead turn ≤ 4°/s).
- **Moves**: lateral (about 45 %), push-in (about 40 %), pull-out (about 10 %), crane (about 5-10 %), almost no static
  shots (2 of 101 in the references); alternate push and lateral from cut to cut.
- **Foreground**: frame through a door edge, fin, plant or chair in about a third of the shots, with parallax
  (`shots/amjJ0A3gg5U/s03_0005.9s.jpg`, `shots/amjJ0A3gg5U/s09_0026.4s.jpg`).
- **Depth of field**: wides deep (f/5.6-8 equivalent); details f/1.4-2.8 with focus at 0.5-1.5 m. One rack focus per
  sequence at most, pulled over about 1.2 s during a slow lateral move (`hd/4SRDX6Rmr3o/s12_037.68s.jpg`).
- **Shot length and order**: 1 bar (3.00 s) per shot, at most two ½-bar detail inserts, 2 bars for at most three
  heroes (exterior open, living wide, finale), as kVDoOivVNQc. Each room goes wide → detail → medium or reveal. Cut on
  bar lines (±1 frame). The lateral direction may reverse across a cut (the references reverse
  it as often as they keep it). Hard cuts inside a section; a dip to black (0.35 s down, 0.45 s up) between sections;
  a foreground-leaf wipe is allowed in the garden. One fade from black at the start and the end card on black.
  No dissolves, zooms or spin transitions.

---

## 6. Grade
- **Tone mapping**: filmic with a soft highlight roll-off (Blender: AgX, "Medium High Contrast" look) so windows
  keep detail; mild bloom on practical lights only; light vignette; fine grain.
- **Targets** for interior frames, measured on the references: mean luma 100-125 (0-255); p5 about 25-40 and p95
  about 200-225 (no crushed blacks; whites only in windows and lamps); warmth b* +8 to +14 (amjJ0A3gg5U +15,
  NErMeyBrYTE +9, kVDoOivVNQc +10); saturation 25-35 %. The exterior morning is warm (b* about +10); the blue hour is
  cool sky (b* about -3) with warm windows.
- **Aspect**: deliver 16:9. A 2.39:1 letterboxed version is optional; 4SRDX6Rmr3o uses about 2.2:1 bars
  (`stills/4SRDX6Rmr3o-maxres1.jpg`).

---

## 7. Titles
- References keep titles to the first and last shots: small, white, one typeface (`tiles/amjJ0A3gg5U/t0000979.jpg`
  lower-left name + subtitle; `shots/amjJ0A3gg5U/s15_0044.0s.jpg` end card; `shots/kVDoOivVNQc/s19_0060.1s.jpg`
  credits). None of them labels every room. The Indian tours do, with big stickers, and it cheapens them
  (`stills/M-STIsj51aA-maxres2.jpg`, `stills/2WLd1zCVX9g-maxres3.jpg`).
- Ours: keep the serif "Sri Afsar Residence" title on the morning hero and the night end card (it already matches
  `../film/storyboard-1.jpg` #1). Shrink the room labels to a 2-line lower-left text (room name + size) with a
  cap height of about 2.2 % of frame height and no solid card (or a very faint blur plate). Show each label only on the
  first shot of a room: in 0.5 s after the cut, hold 2 s, fade 0.4 s.

## 8. Music and pace
- Our track (`../film/music.wav`, 92 s): the beat-level estimate is ambiguous (peaks at 61, 81.5 and 89 bpm), but the
  bar-level repeat is clearly **3.00 s** (onset autocorrelation 1.2 at 3.00 s vs 0.4 at 2.94 s; 1.3 at 6.00 s vs 0.7 at
  5.88 s). So 80 bpm, 1 bar = 3.00 s, practically the kVDoOivVNQc cadence (3.04 s at 79.5 bpm, measured on the full
  video; its cuts sit on the beat, phase error 0.11 beat vs 0.25 by chance). Our current 6 s shots are 2 bars; confirm by ear.
- Cut every bar; ½-bar cuts only for at most two detail inserts (none of the beat-locked references cuts faster than
  its bar: NErMeyBrYTE's 2.00 s is one bar at 120 bpm); hold 2 bars on the three heroes. Place each cut on the bar
  line (±1 frame); the references show no consistent lead or lag. Calm piano/ambient with a soft pulse; let the music swell into the blue-hour finale.

## 9. Proposed shot list (31 bars × 3.00 s = 93 s, the current film's 1:33)
| # | Room | Shot | Bars |
|---|---|---|---|
| 1 | Exterior | Morning hero, 35 mm, low, slow push, title | 2 |
| 2 | Exterior | Teak fins in sun, 85 mm truck | 1 |
| 3 | Exterior | Leaf → stone + wall light rack focus | 1 |
| 4 | Exterior | Gate, porch, car, 35 mm lateral | 1 |
| 5 | Living | Threshold into the double height | 1 |
| 6 | Living | Wide with fin-shadow stripes, lateral | 2 |
| 7 | Living | Crane rise to walkway + pendant | 1 |
| 8 | Living | Coffee-table detail, 85 mm | 1 |
| 9 | Living | Fluted teak wall, 50 mm lateral | 1 |
| 10 | Dining | Dining wide, push | 1 |
| 11 | Kitchen | Island stone top + tap, lateral | 1 |
| 12 | Kitchen | Under-cabinet light detail | ½ |
| 13 | Kitchen | Push toward the garden glass | 1 |
| 14 | Stair | Look-up, crane along the flight | 1 |
| 15 | Stair | Tread + step light detail | ½ |
| 16 | Walkway | Lateral truck along the walkway | 1 |
| 17 | Walkway | Look-down into the living room | 1 |
| 18 | Master | Wide at 1.0 m, push | 1 |
| 19 | Master | Bedside lamp detail | 1 |
| 20 | Master | Walk-in wardrobe lateral | 1 |
| 21 | Sitting | Seat steps wide, lateral | 1 |
| 22 | Sitting | Cushion/book detail | 1 |
| 23 | Balcony | Push toward the railing and street | 1 |
| 24 | Balcony | Palm-leaf rack focus | 1 |
| 25 | Cutaway | First floor, roof off | 2 |
| 26 | Cutaway | Ground floor, roof off | 2 |
| 27 | Exterior | Blue-hour finale + end card | 2 |

## 10. Reference frames to place our renders beside
| Our shot | Reference |
|---|---|
| Exterior finale (27) | `stills/9lUT_BkBP6A-maxres1.jpg`, `stills/9lUT_BkBP6A-maxresdefault.jpg` |
| Living wide with fin shadows (6) | `shots/amjJ0A3gg5U/s08_0022.5s.jpg`, `stills/amjJ0A3gg5U-maxres2.jpg` |
| Fluted teak TV wall (9) | `stills/NErMeyBrYTE-maxres3.jpg` |
| Dining (10) | `stills/NErMeyBrYTE-maxres2.jpg` |
| Island kitchen (11, 13) | `stills/amjJ0A3gg5U-maxres1.jpg` |
| Details (8, 19, 22) | `stills/amjJ0A3gg5U-maxres3.jpg` |
| Master bedroom (18) | `stills/VFdrOLwzA10-maxres1.jpg` |
| Exterior / balcony rack focus (3, 24) | `stills/4SRDX6Rmr3o-maxresdefault.jpg` |
| Veneer at real scale | `stills/kVDoOivVNQc-maxres3.jpg` |

## 11. Don't
- No stock footage of people (`stills/kVDoOivVNQc-maxres2.jpg`). No subscribe, download or dimension stickers. No
  lens-flare titles (`tiles/M-STIsj51aA/` around 83.8 s). No flat midday sun. No ultra-wide lens. No blown-white
  windows. No visible texture tiling.
- Don't invent house facts: fin sizes, room sizes and levels come from the approved drawings only.
