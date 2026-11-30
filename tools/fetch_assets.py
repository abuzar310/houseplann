#!/usr/bin/env python3
"""Download the CC0 textures, sky and models the model uses from Poly Haven (polyhaven.com, CC0: free for any use,
no credit required; credited in public/assets/CREDITS.md anyway).

    python3 tools/fetch_assets.py          # skips files already there

Textures: 1k JPG colour, normal (OpenGL) and ARM (ambient occlusion, roughness, metalness) maps.
"""
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "public/assets"

TEXTURES = {
    # id: what it is used for
    "laminate_floor_02": "bedroom floors",
    "laminate_floor_03": "lounge, sitting room and wardrobe floors",
    "marble_01": "living, dining, foyer, corridor floors",
    "granite_tile": "stairs, porch",
    "floor_tiles_09": "bathroom floors, pool lining (tinted)",
    "floor_tiles_02": "kitchen floor",
    "floor_tiles_04": "sit-outs, balcony",
    "castle_wall_slates": "stone cladding on the facade",
    "patterned_brick_floor": "parking pavers",
    "leafy_grass": "lawn",
    "pebble_cemented_floor": "pebble court",
    "concrete_floor_02": "utility, roof terrace",
    "asphalt_02": "road",
    "plastered_wall_04": "wall plaster (normal map only)",
    "wood_floor_deck": "pool deck",
}
HDRI = {"kloofendal_48d_partly_cloudy_puresky": ["1k", "2k"]}
MODELS = {
    "modern_arm_chair_01": "armchairs",
    "modern_coffee_table_01": "coffee tables",
    "modern_wooden_cabinet": "sideboards and TV units",
    "side_table_01": "bedside tables",
    "potted_plant_02": "plants",
    "potted_plant_04": "plants",
    "ceiling_fan": "ceiling fans",
    "modern_ceiling_lamp_01": "pendant lamps",
    "outdoor_table_chair_set_01": "balcony and sit-out furniture",
}


def get(url, dest):
    if dest.exists() and dest.stat().st_size > 0:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "houseplann-asset-fetch"})
    with urllib.request.urlopen(req, timeout=120) as r:
        dest.write_bytes(r.read())
    return True


def files(asset):
    req = urllib.request.Request(f"https://api.polyhaven.com/files/{asset}", headers={"User-Agent": "houseplann-asset-fetch"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def main():
    credits = ["# Asset credits", "", "All from Poly Haven (https://polyhaven.com), CC0 (public domain): free for any use.", "",
               "The teak texture (`tex/teak/`) is from Abuzar Industries' own footage of its yard.", ""]
    for tid, use in TEXTURES.items():
        f = files(tid)
        maps = {"diff": f["Diffuse"]["1k"]["jpg"]["url"], "nor": f["nor_gl"]["1k"]["jpg"]["url"],
                "arm": f["arm"]["1k"]["jpg"]["url"]}
        for k, url in maps.items():
            if get(url, OUT / "tex" / tid / f"{k}.jpg"):
                print("got", tid, k)
        credits.append(f"- `tex/{tid}/`: [{tid}](https://polyhaven.com/a/{tid}), {use}")
    for hid, sizes in HDRI.items():
        f = files(hid)
        for s in sizes:
            if get(f["hdri"][s]["hdr"]["url"], OUT / "hdri" / f"{hid}_{s}.hdr"):
                print("got", hid, s)
        credits.append(f"- `hdri/{hid}_*.hdr`: [{hid}](https://polyhaven.com/a/{hid}), sky and light")
    for mid, use in MODELS.items():
        f = files(mid)
        g = f["gltf"]["1k"]["gltf"]
        base = OUT / "models" / mid
        get(g["url"], base / Path(g["url"]).name)
        for rel, inc in g.get("include", {}).items():
            get(inc["url"], base / rel)
        print("got model", mid)
        credits.append(f"- `models/{mid}/`: [{mid}](https://polyhaven.com/a/{mid}), {use}")
    (OUT / "CREDITS.md").write_text("\n".join(credits) + "\n")


if __name__ == "__main__":
    sys.exit(main())
