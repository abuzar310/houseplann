#!/usr/bin/env python3
"""Download the extra CC0 assets (Poly Haven, polyhaven.com) the Blender scene uses on top of public/assets.

    python3 tools/blender/fetch_assets.py <cache dir>      # skips files already there

They are not committed: the stills and the film are rendered from the cache. Credits: all CC0 (public domain).
"""
import json
import sys
import urllib.request
from pathlib import Path

UA = {"User-Agent": "houseplann-blender-fetch"}
# textures: id -> maps wanted (1k JPG)
TEXTURES = {
    "cotton_jersey": ["Diffuse", "nor_gl", "arm"],          # sofa fabric (normal + roughness; colour set in the shader)
    "poly_wool_herringbone": ["Diffuse", "nor_gl", "arm"],  # woven rug
    "velour_velvet": ["Diffuse", "nor_gl", "arm"],          # cushions, drapes
    "curly_teddy_natural": ["Diffuse", "nor_gl", "arm"],    # boucle cushions
    "waffle_pique_cotton": ["Diffuse", "nor_gl", "arm"],    # knitted throw
    "rough_linen": ["Diffuse", "nor_gl", "arm"],            # linen
}
MODELS = {
    "island_tree_02": "trees in the front yard and across the road",
    "shrub_03": "shrubs",
    "shrub_04": "shrubs",
    "periwinkle_plant": "flowers in the planter ledge",
    "shrub_sorrel_01": "flowers in the planter ledge",
    "ceramic_vase_01": "vase",
    "ceramic_vase_02": "vase",
    "ceramic_vase_04": "vase",
    "pachira_aquatica_01": "large indoor plant",
    "fern_02": "fern",
    "calathea_orbifolia_01": "indoor plant",
    "mid_century_lounge_chair": "lounge chair",
    "potted_plant_01": "bonsai on the console",
}


def get(url, dest):
    if dest.exists() and dest.stat().st_size > 0:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        data = r.read()
    dest.write_bytes(data)
    return True


def files(asset):
    with urllib.request.urlopen(urllib.request.Request(f"https://api.polyhaven.com/files/{asset}", headers=UA), timeout=60) as r:
        return json.load(r)


def main(out):
    out = Path(out)
    for tid, maps in TEXTURES.items():
        f = files(tid)
        for m in maps:
            name = {"Diffuse": "diff", "nor_gl": "nor", "arm": "arm"}[m]
            if get(f[m]["1k"]["jpg"]["url"], out / "tex" / tid / f"{name}.jpg"):
                print("got", tid, name, flush=True)
    for mid in MODELS:
        f = files(mid)
        g = f["gltf"]["1k"]["gltf"]
        base = out / "models" / mid
        get(g["url"], base / Path(g["url"]).name)
        for rel, inc in g.get("include", {}).items():
            get(inc["url"], base / rel)
        print("got model", mid, flush=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "assets_cache"))
