"""Shot list of the first-cut film (no bpy here: the renderer, the assembler and run.sh all read it).

First cut, 2 Dec 2026: only the rooms that are built and styled (front, living, dining + kitchen, master bedroom),
cut to the brief's rules (docs/film/BRIEF.md sections 1b, 5, 8, 9):
- 1 bar = 3.00 s (80 bpm); 2 bars only for the opening, the living-room wide and the ending;
- one constant-speed move per shot, already moving at the cut (no ease), except the film's first and last shots;
- truck about 2 % of the frame width per second, push about 4 % per second (interiors 10-15 cm/s), bedroom slower;
- hard cuts inside a section, a dip to black between sections, fade in at the start, end card on black.
Each shot starts from one of build_scene.SHOTS (its camera, time of day, exposure, white balance and grade), so the
middle frame of a shot sits on, or next to, a framing already approved as a still.

Fields:
  base     a key of build_scene.SHOTS
  move     "push" (along the view), "pull", "truck" (along the camera's right; negative = left), "crane" (up)
  metres   travel over the whole shot, centred on the base camera position (or see anchor)
  anchor   "start": the move starts on the base camera instead (when there is a wall right behind it)
  lens     focal length in mm (the brief: never wider than 20 mm)
  look     optional (x, y, z) plan-feet target that replaces the base target
  ease     "in" (first shot) or "out" (last shot); none otherwise
  light    "simple": daylight does the work, so film.py --cheap marked may cut bounces here with no visible loss
           (checked on 2 Dec 2026: the living room looks the same, the kitchen's back wall goes grey)
  section  shots of one section are hard cuts; a new section starts with a dip to black
  title    optional overlay text (the assembler draws it)
"""
FPS = 24
BAR = 3.0  # seconds

SHOTS = [
    dict(id="01_front_push", base="front", move="push", metres=1.6, lens=28, bars=2, ease="in", light="simple", section="outside",
         title="Sri Afsar Residence"),
    dict(id="02_front_truck", base="front", move="truck", metres=0.9, lens=35, bars=1, light="simple", section="outside"),
    dict(id="03_living_wide", base="living", move="truck", metres=-0.7, lens=20, bars=2, light="simple", section="ground"),
    dict(id="04_living_push", base="living", move="push", metres=0.45, lens=24, bars=1, light="simple", section="ground"),
    dict(id="05_living_rise", base="living", move="crane", metres=0.3, lens=22, bars=1, light="simple", section="ground"),
    dict(id="06_kitchen_push", base="kitchen", move="push", metres=0.45, lens=20, bars=1, section="ground",
         anchor="start"),
    dict(id="07_kitchen_truck", base="kitchen", move="truck", metres=-0.36, lens=24, bars=1, section="ground"),
    dict(id="08_master_push", base="master", move="push", metres=0.36, lens=20, bars=1, section="first"),
    dict(id="09_master_truck", base="master", move="truck", metres=0.2, lens=24, bars=1, section="first"),
    dict(id="10_front_pull", base="front", move="pull", metres=1.4, lens=28, bars=2, ease="out", light="simple", section="end"),
]

END_CARD = dict(seconds=3.0, title="Sri Afsar Residence", subtitle="Chitradurga")


def frames(shot):
    return int(round(shot["bars"] * BAR * FPS))


def by_id(sid):
    for s in SHOTS:
        if s["id"] == sid:
            return s
    raise KeyError(sid)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["ids"]:
        print(" ".join(s["id"] for s in SHOTS))
    elif sys.argv[1:] == ["music"]:   # bars of music for the whole film, and the bar where the last shot starts
        import math
        body = sum(s["bars"] for s in SHOTS)
        print(body + math.ceil(END_CARD["seconds"] / BAR), body - SHOTS[-1]["bars"])
    else:
        total = sum(frames(s) for s in SHOTS)
        for s in SHOTS:
            print(f'{s["id"]:18s} {s["base"]:8s} {s["move"]:6s} {s["metres"]:+.2f} m  {s["lens"]} mm  {frames(s)} frames')
        print(f"{len(SHOTS)} shots, {total} frames, {total / FPS:.0f} s + {END_CARD['seconds']:.0f} s end card")
