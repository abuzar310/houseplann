"""Export the styled Blender scene as the website's walkable model, with its light baked in.

  blender -b --factory-startup --python-exit-code 1 -P tools/blender/export_web.py -- --extra DIR --out DIR \
      [--furniture furniture.glb] [--size 2048] [--samples 192] [--quick] [--hour 8.0] [--no-bake]

The website cannot trace light as Cycles does, so the light is worked out here once and stored:
  - big, flat things (walls, floors, ceilings, the site, plain furniture) get a second set of UVs and a lightmap
    picture per group (lm_a, lm_b, lm_c, lm_d);
  - dense, soft things (cushions, plants in pots, decor) get the light stored per vertex;
  - the sun's direct light is left out of both: the website adds it live with a shadow map, so sun patches stay sharp.
    What is stored is the sky, the lamps and all bounced light (the sun's bounce included).
Models placed many times (trees, shrubs, planter flowers) stay shared and get a simple shade per vertex instead.

The film styled only the rooms it showed. --furniture brings in the website's own furniture for the others
(tools/web_furniture.cjs makes the file), and every indoor room without a lamp gets a plain ceiling light.

Written to OUT: house.glb (geometry, simple materials, textures), lm_<group>.npy (light, linear, float16, with a
fourth channel that marks the texels a lit surface uses) and bake.json (sun, sky, ranges, a light-meter reading
per room). tools/blender/pack_web.py turns those into the files the website loads.
"""
import argparse
import ctypes
import hashlib
import json
import math
import os
import random
import shutil
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_argv = sys.argv
sys.argv = ["export_web.py"]
import bmesh  # noqa: E402
import bpy  # noqa: E402
import build_scene as bs  # noqa: E402
import numpy as np  # noqa: E402
sys.argv = _argv
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

VC_RANGE = 16.0          # per-vertex light is stored as light / VC_RANGE, clipped to 0..1
DENSE = 1000.0           # triangles per square metre: above this an object stores its light per vertex
SHARED = ("island_tree_02", "periwinkle_plant", "shrub_03", "shrub_04", "shrub_sorrel_01")   # outdoor, placed many times
CARDS = ("leaves", "branches", "periwinkle", "shrub", "fern", "calathea")    # materials made of loose leaf cards
T0 = time.time()


def say(*a):
    print(f"[web {time.time() - T0:6.0f}s]", *a, flush=True)


# ------------------------------------------------------------------------------------------------ library models
# (name part, triangles to keep, per material: "cards" = drop loose leaves at random and grow the rest)
THIN = [
    ("island_tree_02", {"island_tree_02_leaves": 9000, "island_tree_02_branches": 4500, "island_tree_02": 1500}),
    ("potted_plant_01_leaves", 9000), ("potted_plant_01_pebbles", 1500), ("potted_plant_01_pot", 1500),
    ("potted_plant_01_stem", 900), ("ceramic_vase", 1400), ("shrub_04", {"shrub_04": 2500}),
    ("shrub_03", {"shrub_03": 900}), ("pachira_aquatica_01_leaves", 7000), ("pachira_aquatica_01_bark", 1500),
    ("modern_wooden_cabinet_body", 5000), ("modern_wooden_cabinet_door", 900), ("mid_century_lounge_chair", 4000),
    ("periwinkle_plant", {"periwinkle_plant": 900}), ("calathea_orbifolia", 3000), ("potted_plant_04", 2000),
]


def is_cards(name):
    return any(k in name for k in CARDS)


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def islands(bm, slots=None):
    """loose parts of a bmesh (lists of faces), optionally only those that start on a face with one of `slots`"""
    seen = bytearray(len(bm.faces))
    for f in bm.faces:
        if seen[f.index] or (slots is not None and f.material_index not in slots):
            continue
        stack, part = [f], [f]
        seen[f.index] = 1
        while stack:
            g = stack.pop()
            for v in g.verts:
                for h in v.link_faces:
                    if not seen[h.index]:
                        seen[h.index] = 1
                        stack.append(h)
                        part.append(h)
        yield part


def thin_cards(me, slot, keep, rnd):
    """keep a random share of the loose parts that use material `slot`, grown so the plant keeps its fullness"""
    grow = min(3.0, (1.0 / keep) ** 0.4)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    kill = []
    for part in islands(bm, {slot}):
        if rnd.random() > keep:
            kill.extend(part)
            continue
        vs = {v for g in part for v in g.verts}
        c = sum((v.co for v in vs), Vector()) / len(vs)
        for v in vs:
            v.co = c + (v.co - c) * grow
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(me)
    bm.free()


def collapse(me, ratio):
    """the Decimate modifier (collapse), returned as a new mesh"""
    ob = bpy.data.objects.new("tmp decimate", me)
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new("d", "DECIMATE")
    md.ratio = max(0.01, min(1.0, ratio))
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    bpy.data.objects.remove(ob)
    return new


def thin_assets(used):
    """lighter copies of the heavy library models (the film can afford a million-triangle tree, a phone cannot)"""
    rnd = random.Random(11)
    for vc in used:
        src = next((o for o in vc.objects if o.type == "MESH"), None)
        rule = next((r for key, r in THIN if key in vc.name), None)
        if src is None or rule is None:
            continue
        me = src.data
        n0 = tris(me)
        if isinstance(rule, dict):      # per material
            counts = {}
            for p in me.polygons:
                counts[p.material_index] = counts.get(p.material_index, 0) + len(p.vertices) - 2
            solid = 1.0
            for i, m in enumerate(me.materials):
                target, have = rule.get(m.name), counts.get(i, 0)
                if not target or have <= target * 1.2:
                    continue
                if is_cards(m.name):
                    thin_cards(me, i, target / have, rnd)
                else:
                    solid = min(solid, target / have)
            if solid < 1.0:
                # collapse only the solid part: split it off, decimate, put it back
                bm = bmesh.new()
                bm.from_mesh(me)
                card_slots = {i for i, m in enumerate(me.materials) if is_cards(m.name)}
                cards = [f for f in bm.faces if f.material_index in card_slots]
                rest = bpy.data.meshes.new("solid")
                for m in me.materials:
                    rest.materials.append(m)
                bm2 = bm.copy()
                bmesh.ops.delete(bm2, geom=[f for f in bm2.faces if f.material_index in card_slots], context="FACES")
                bm2.to_mesh(rest)
                bm2.free()
                bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in card_slots], context="FACES")
                small = collapse(rest, solid)
                bm.from_mesh(small)
                bm.to_mesh(me)
                bm.free()
                bpy.data.meshes.remove(rest)
                bpy.data.meshes.remove(small)
        elif n0 > rule * 1.2:
            new = collapse(me, rule / n0)
            new.name = me.name
            src.data = new
            me = new
        me.update()
        say(f"thin {vc.name.split(':', 1)[1]}: {n0} -> {tris(me)} triangles")


def realise_instances():
    """collection instances (the library models) become real objects; returns {object: stays shared?}"""
    vl = bpy.context.view_layer
    vl.update()
    empties = [o for o in vl.objects if o.type == "EMPTY" and o.instance_type == "COLLECTION" and o.instance_collection]
    used = []
    for e in empties:
        if e.instance_collection not in used:
            used.append(e.instance_collection)
    thin_assets(used)
    made = {}
    for e in empties:
        vc = e.instance_collection
        off = Matrix.Translation(-Vector(vc.instance_offset))
        for src in vc.objects:
            if src.type != "MESH":
                continue
            ob = bpy.data.objects.new(vc.name.split(":", 1)[1].replace(":", " "), src.data)
            e.users_collection[0].objects.link(ob)
            ob.matrix_world = e.matrix_world @ off @ src.matrix_world
            if not e.visible_shadow:     # the trees across the road: no shadow on the house (as in the film)
                ob.visible_shadow = False
                ob.name = "noshadow " + ob.name
            made[ob] = any(k in vc.name for k in SHARED)
        bpy.data.objects.remove(e)
    vl.update()
    say(f"{len(made)} placed library models, {sum(made.values())} of them shared")
    return made


# ------------------------------------------------------------------------------------------------ the other rooms
def import_web_furniture(path, M):
    """The website's own furniture for the rooms this scene leaves empty (made by tools/web_furniture.cjs).
    It arrives in plan feet with glTF axes; materials named M:<key> become this scene's material of that key."""
    vl = bpy.context.view_layer
    vl.active_layer_collection = vl.layer_collection.children["house"].children["styling"]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=True)
    vl.update()
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        o["web"] = 1
    # imported axes: (north, -east, up) in feet -> Blender metres (east, north, up)
    T = Matrix(((0, -bs.FT, 0, 0), (bs.FT, 0, 0, 0), (0, 0, bs.FT, 0), (0, 0, 0, 1)))
    for o in new:
        if o.parent is None:
            o.matrix_world = T @ o.matrix_world
    scaled = set()
    for o in new:
        if o.type != "MESH":
            continue
        ours = False
        for slot in o.material_slots:
            if slot.material and slot.material.name.startswith("M:"):
                slot.material = getattr(M, slot.material.name[2:].split(".")[0])
                ours = True
        if ours and o.data not in scaled and o.data.uv_layers:       # the app's UVs are in feet, this scene's in metres
            scaled.add(o.data)
            uv = np.zeros(len(o.data.loops) * 2, dtype=np.float32)
            o.data.uv_layers[0].data.foreach_get("uv", uv)
            o.data.uv_layers[0].data.foreach_set("uv", uv * bs.FT)
    vl.update()
    say(f"website furniture: {sum(1 for o in new if o.type == 'MESH')} objects from {Path(path).name}")


def room_lights(plan, M):
    """A plain ceiling light in every indoor room that has no lamp yet (the film lit only the rooms it showed)."""
    FT = bs.FT
    lamps = [o.matrix_world.translation for o in bpy.data.objects if o.type == "LIGHT" and o.data.type != "SUN"]
    coll = bpy.data.collections["lights"]
    styling = bpy.data.collections["styling"]
    lights = bs.Lights(coll)
    lens = M.emit("ceiling light", 3000, 8.0)
    n = 0
    for k, top in (("gf", "ff"), ("ff", "roof")):
        y0, ceil = plan["levels"][k], plan["levels"][top] - plan["slab"]
        for r in plan["floors"][k]["rooms"]:
            if r["name"] in bs.OUTDOOR or r["name"] == "Indoor garden" or r["area"] < 20:
                continue
            if any(bs.point_in_poly(p.y / FT, p.x / FT, r["poly"]) and y0 - 0.5 < p.z / FT < ceil + 0.5 for p in lamps):
                continue
            x, z = r["label"]
            if not bs.point_in_poly(x, z, r["poly"]):
                continue
            watts = min(140.0, max(20.0, 0.7 * r["area"]))
            lights.area(f"ceiling {k} {r['name']}", bs.V(x, ceil - 0.25, z), (0.45, 0.45), watts, 3000)
            bs.cyl(f"ceiling light {k} {r['name']}", 0.16, 0.03, bs.V(x, ceil - 0.1, z), lens, styling, verts=24)
            n += 1
    say(f"ceiling lights added in {n} rooms without a lamp")


# ------------------------------------------------------------------------------------------------ groups
def is_lamp_material(m):
    if not m or not m.node_tree:
        return False
    ids = {n.bl_idname for n in m.node_tree.nodes}
    return "ShaderNodeEmission" in ids and not ids & {"ShaderNodeBsdfPrincipled", "ShaderNodeBsdfDiffuse"}


def make_real(ob):
    """modifiers applied, own mesh, one UV layer called UVMap, no colour layers"""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear()
    ob.data = me
    while len(me.uv_layers) > 1:
        me.uv_layers.remove(me.uv_layers[-1])
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    me.uv_layers[0].name = "UVMap"
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    return me


def area_of(ob):
    m = ob.matrix_world
    me = ob.data
    co = [m @ v.co for v in me.vertices]
    a = 0.0
    me.calc_loop_triangles()
    for t in me.loop_triangles:
        p, q, r = (co[i] for i in t.vertices)
        a += (q - p).cross(r - p).length / 2
    return a


def join(obs, name):
    if not obs:
        return None
    tgt = obs[0]
    if len(obs) > 1:
        with bpy.context.temp_override(active_object=tgt, object=tgt, selected_objects=obs, selected_editable_objects=obs):
            bpy.ops.object.join()
    tgt.name = name
    tgt.data.name = name
    # the join keeps the first object's transform: bake it in, so the object sits at the origin
    tgt.data.transform(tgt.matrix_world)
    tgt.matrix_world = Matrix.Identity(4)
    return tgt


def make_groups(placed):
    """every mesh in view is sorted into: lm_a..lm_d (lightmapped), vc (light per vertex), clear (glass, water),
    lamps (glowing parts), or stays on its own as a shared model"""
    vl = bpy.context.view_layer
    groups = {k: [] for k in ("lm_a", "lm_b", "lm_c", "lm_d", "vc", "clear", "lamps")}
    shared = []
    for ob in [o for o in vl.objects if o.type == "MESH"]:
        if ob.hide_render:
            bpy.data.objects.remove(ob)
            continue
        if placed.get(ob):
            shared.append(ob)
            continue
        me = make_real(ob)
        names = {s.material.name for s in ob.material_slots if s.material}
        mats = [s.material for s in ob.material_slots if s.material]
        n, a = tris(me), max(area_of(ob), 1e-9)
        coll = ob.users_collection[0].name
        dens = me.attributes.new("lmdens", "FLOAT", "FACE")
        dens.data.foreach_set("value", [1.0] * len(me.polygons))
        if names & {"glass", "water"}:
            k = "clear"
        elif mats and all(is_lamp_material(m) for m in mats):
            k = "lamps"
        elif ob.name in ("structure_gf", "fixtures"):
            k = "lm_a"
        elif ob.name in ("structure_ff", "structure_roof"):
            k = "lm_b"
        elif n / a >= DENSE:
            k = "vc"
            web = bool(ob.get("web"))
            if n > (3000 if web else 1500) and not any(is_cards(x) for x in names):
                # cushions and pillows are subdivided far finer than a browser needs; some of the website's own
                # models (a fan, a pot of soil) even more so
                ratio = min(0.6, max(0.2, 3500.0 * a / n)) if web else 0.45
                ob.data = collapse(me, ratio)
                bpy.data.meshes.remove(me)
                me = ob.data
        elif coll == "surroundings":
            k = "lm_c"
            if a > 300:        # the ground and the far wall: coarse light is enough
                dens.data.foreach_set("value", [0.2] * len(me.polygons))
        else:
            k = "lm_d"
        groups[k].append(ob)
    out = {}
    for k, obs in groups.items():
        n = len(obs)
        ob = join(obs, k)
        if ob:
            out[k] = ob
            say(f"group {k}: {n} objects, {tris(ob.data)} triangles, {area_of(ob):.0f} m2, {len(ob.material_slots)} materials")
    say(f"shared models: {len(shared)} objects, {len({o.data for o in shared})} meshes, "
        f"{sum(tris(o.data) for o in shared)} triangles drawn")
    return out, shared


# ------------------------------------------------------------------------------------------------ hidden faces
SEE_THROUGH = ("glass", "water", "sheer", "tint")


def drop_hidden_faces(groups):
    """Faces buried in another solid (a wall's foot on the slab, the ends of boxes that touch, a cabinet's back
    against the wall) get no light and are never seen. Without them the lightmap has more room, and no black
    piece sits next to a lit one. A face goes only if, from many points on it, every ray into the open hits the
    inside of something."""
    solid, polys = [], []
    for k in ("lm_a", "lm_b", "lm_c", "lm_d", "vc"):
        ob = groups.get(k)
        if not ob:
            continue
        me = ob.data
        clear = {i for i, sl in enumerate(ob.material_slots)
                 if sl.material and (sl.material.name.split(".")[0] in SEE_THROUGH or is_lamp_material(sl.material))}
        base = len(solid)
        solid.extend(v.co.copy() for v in me.vertices)          # the groups sit at the origin (see join)
        polys.extend([base + i for i in p.vertices] for p in me.polygons if p.material_index not in clear)
    tree = BVHTree.FromPolygons(solid, polys, all_triangles=False, epsilon=0.0)
    rnd = random.Random(5)
    tilt = math.radians(75)
    for k in ("lm_a", "lm_b", "lm_c", "lm_d"):
        ob = groups.get(k)
        if not ob:
            continue
        me = ob.data
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        kill = []
        area0 = sum(f.calc_area() for f in bm.faces)
        for f in bm.faces:
            n = f.normal
            if n.length < 0.5:
                continue
            t1 = n.orthogonal().normalized()
            t2 = n.cross(t1)
            dirs = [n] + [(n * math.cos(tilt) + (t1 * math.cos(a) + t2 * math.sin(a)) * math.sin(tilt)).normalized()
                          for a in (0.4, 0.4 + math.pi / 2, 0.4 + math.pi, 0.4 + 1.5 * math.pi)]
            c = f.calc_center_median()
            pts = [c] + [c + (v.co - c) * 0.9 for v in f.verts]
            for _ in range(min(60, int(f.calc_area() / 0.04))):       # big faces: a point every 20 cm or so
                w = [rnd.random() for _ in f.verts]
                tot = sum(w)
                pts.append(sum((v.co * (x / tot) for v, x in zip(f.verts, w)), Vector()))
            hidden = True
            for p in pts:
                o = p + n * 0.0003
                for d in dirs:
                    loc, hn, idx, dist = tree.ray_cast(o, d)
                    if loc is None or hn.dot(d) <= 1e-6:
                        hidden = False
                        break
                if not hidden:
                    break
            if hidden:
                kill.append(f)
        gone = sum(f.calc_area() for f in kill)
        n_kill = len(kill)
        if kill:
            bmesh.ops.delete(bm, geom=kill, context="FACES")
            loose = [v for v in bm.verts if not v.link_faces]
            if loose:
                bmesh.ops.delete(bm, geom=loose, context="VERTS")
            bm.to_mesh(me)
            me.update()
        bm.free()
        say(f"hidden faces {k}: {n_kill} removed, {100 * gone / max(area0, 1e-9):.0f} % of its area")


# ------------------------------------------------------------------------------------------------ lightmap UVs
def uv_islands(me, layer):
    """how many separate pieces the UV layout has"""
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv[layer]
    parent = list(range(len(bm.faces)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for e in bm.edges:
        fs = e.link_faces
        if len(fs) != 2:
            continue
        la = {l.vert.index: l[uvl].uv for l in fs[0].loops if l.vert in e.verts}
        lb = {l.vert.index: l[uvl].uv for l in fs[1].loops if l.vert in e.verts}
        if all((la[k] - lb[k]).length < 1e-5 for k in la):
            parent[find(fs[0].index)] = find(fs[1].index)
    n = len({find(i) for i in range(len(bm.faces))})
    bm.free()
    return n


def lightmap_uv(ob, size, margin_px=3, weld=False, quiet=False):
    me = ob.data
    if weld:
        # boxes that touch become one surface, so a wall is one piece of the lightmap and not twenty
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
        bm.to_mesh(me)
        bm.free()
    if "lm" in me.uv_layers:
        me.uv_layers.remove(me.uv_layers["lm"])
    me.uv_layers.new(name="lm", do_init=False)
    me.uv_layers.active = me.uv_layers["lm"]
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0, correct_aspect=True,
                             scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    # coarse parts: shrink their islands before packing
    dens = np.zeros(len(me.polygons), dtype=np.float32)
    me.attributes["lmdens"].data.foreach_get("value", dens)
    if (dens < 0.999).any():
        uv = np.zeros(len(me.loops) * 2, dtype=np.float32)
        me.uv_layers["lm"].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        start = np.zeros(len(me.polygons), dtype=np.int32)
        total = np.zeros(len(me.polygons), dtype=np.int32)
        me.polygons.foreach_get("loop_start", start)
        me.polygons.foreach_get("loop_total", total)
        per_loop = np.repeat(dens, total)
        uv *= per_loop[:, None]
        me.uv_layers["lm"].data.foreach_set("uv", uv.ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=margin_px / size, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")
    # how fine is it: UV area against real area
    uv = np.zeros(len(me.loops) * 2, dtype=np.float32)
    me.uv_layers["lm"].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    me.calc_loop_triangles()
    lt = np.zeros(len(me.loop_triangles) * 3, dtype=np.int32)
    me.loop_triangles.foreach_get("loops", lt)
    a, b, c = (uv[lt.reshape(-1, 3)[:, i]] for i in range(3))
    uva = np.abs((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])).sum() / 2
    real = area_of(ob)
    if not quiet:
        say(f"lightmap UVs {ob.name}: {uv_islands(me, 'lm')} pieces, {uva * 100:.0f} % of the square used, "
            f"{100 * math.sqrt(real / max(uva, 1e-9)) / size:.1f} cm per texel at {size} px")
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True


# ------------------------------------------------------------------------------------------------ baking
def denoise(light):
    """Open Image Denoise on a lightmap (linear, float): Cycles does not denoise what it bakes, and bounced light
    needs thousands of samples to come out clean without it. Uses the library that ships inside Blender; if it
    cannot be found (it is named differently outside Linux), the picture is returned as it is."""
    c = ctypes
    lib_dir = Path(bpy.app.binary_path).parent / "lib"
    names = sorted(lib_dir.glob("libOpenImageDenoise.so*")) if lib_dir.exists() else []
    if not names:
        say("no Open Image Denoise library next to Blender: the lightmap stays as baked (use more --samples)")
        return light
    lib = c.CDLL(str(names[0]))
    lib.oidnNewDevice.restype = c.c_void_p
    lib.oidnNewDevice.argtypes = [c.c_int]
    lib.oidnCommitDevice.argtypes = [c.c_void_p]
    lib.oidnNewFilter.restype = c.c_void_p
    lib.oidnNewFilter.argtypes = [c.c_void_p, c.c_char_p]
    lib.oidnSetSharedFilterImage.argtypes = [c.c_void_p, c.c_char_p, c.c_void_p, c.c_int] + [c.c_size_t] * 5
    lib.oidnSetFilterBool.argtypes = [c.c_void_p, c.c_char_p, c.c_bool]
    lib.oidnCommitFilter.argtypes = [c.c_void_p]
    lib.oidnExecuteFilter.argtypes = [c.c_void_p]
    lib.oidnGetDeviceError.restype = c.c_int
    lib.oidnGetDeviceError.argtypes = [c.c_void_p, c.POINTER(c.c_char_p)]
    lib.oidnReleaseFilter.argtypes = [c.c_void_p]
    lib.oidnReleaseDevice.argtypes = [c.c_void_p]
    dev = lib.oidnNewDevice(1)        # 1 = CPU
    lib.oidnCommitDevice(dev)
    src = np.ascontiguousarray(light, dtype=np.float32)
    out = np.zeros_like(src)
    h, w, _ = src.shape
    f = lib.oidnNewFilter(dev, b"RT")
    lib.oidnSetSharedFilterImage(f, b"color", src.ctypes.data, 3, w, h, 0, 0, 0)     # 3 = three floats per pixel
    lib.oidnSetSharedFilterImage(f, b"output", out.ctypes.data, 3, w, h, 0, 0, 0)
    lib.oidnSetFilterBool(f, b"hdr", True)
    lib.oidnCommitFilter(f)
    lib.oidnExecuteFilter(f)
    msg = c.c_char_p()
    err = lib.oidnGetDeviceError(dev, c.byref(msg))
    lib.oidnReleaseFilter(f)
    lib.oidnReleaseDevice(dev)
    if err:
        say(f"Open Image Denoise failed ({msg.value}): the lightmap stays as baked")
        return light
    return np.maximum(out, 0)


def spread(light, valid, rounds):
    """texels outside `valid` take the average of their valid neighbours, a ring per round; the rest become black"""
    out = np.where(valid[..., None], light, 0.0).astype(np.float32)
    have = valid.copy()
    for _ in range(rounds):
        if have.all():
            break
        acc = np.zeros_like(out)
        n = np.zeros(have.shape, dtype=np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            ok = np.roll(have, (dy, dx), axis=(0, 1))
            acc += np.roll(out, (dy, dx), axis=(0, 1)) * ok[..., None]
            n += ok
        got = ~have & (n > 0)
        out[got] = acc[got] / n[got][:, None]
        have |= got
    return out


def signature(me, uv=None):
    """a short code for a mesh's shape (and one UV layout): the same code means an earlier bake still fits"""
    h = hashlib.sha1()
    co = np.zeros(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    h.update(np.round(co, 4).tobytes())
    if uv:
        a = np.zeros(len(me.loops) * 2, dtype=np.float32)
        me.uv_layers[uv].data.foreach_get("uv", a)
        h.update(np.round(a, 5).tobytes())
    return h.hexdigest()[:16]


def select_only(ob):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def bake_pass(ob, passes, target, samples, **kw):
    sc = bpy.context.scene
    sc.cycles.samples = samples
    bk = sc.render.bake
    bk.target = target
    bk.use_pass_direct = "DIRECT" in passes
    bk.use_pass_indirect = "INDIRECT" in passes
    bk.use_pass_color = "COLOR" in passes
    select_only(ob)
    t = time.time()
    bpy.ops.object.bake(type="DIFFUSE", pass_filter=passes, target=target, use_clear=True, **kw)
    return time.time() - t


def bake_target(ob, size):
    """a float picture with alpha (the bake sets alpha on the texels a surface covers), selected in every material"""
    img = bpy.data.images.new("bake " + ob.name, size, size, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    for slot in ob.material_slots:
        nt = slot.material.node_tree
        node = nt.nodes.get("BAKE") or nt.nodes.new("ShaderNodeTexImage")
        node.name = "BAKE"
        node.image = img
        for n in nt.nodes:
            n.select = False
        node.select = True
        nt.nodes.active = node
    return img


def drop_unlit_faces(ob, size, weld, samples=16):
    """A first, rough bake at the final size, with every light on. A face on which not one texel gets any light
    is enclosed: the slab under the floor finish, the foot of a wall, the insides of boxes that touch. Such
    faces took almost half of the ground floor's lightmap. They are removed before the real layout is made.
    Faces too thin to cover a few texels are kept: for them the rough bake says nothing."""
    lightmap_uv(ob, size, weld=weld, quiet=True)
    me = ob.data
    img = bake_target(ob, size)
    t = bake_pass(ob, {"DIRECT", "INDIRECT"}, "IMAGE_TEXTURES", samples, uv_layer="lm", margin=0)
    px = np.zeros(size * size * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    px = px.reshape(size, size, 4)                    # row 0 is v = 0
    covered = px[..., 3] > 0.5
    lit = covered & (px[..., :3].sum(axis=2) > 1e-6)
    near = lit.copy()                                 # a texel beside a lit one counts: err toward keeping
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        near |= np.roll(lit, (dy, dx), axis=(0, 1))
    uv = np.zeros(len(me.loops) * 2, dtype=np.float64)
    me.uv_layers["lm"].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2) * size - 0.5               # texel centres sit at whole numbers
    me.calc_loop_triangles()
    n_tri = len(me.loop_triangles)
    loops = np.zeros(n_tri * 3, dtype=np.int32)
    me.loop_triangles.foreach_get("loops", loops)
    poly = np.zeros(n_tri, dtype=np.int32)
    me.loop_triangles.foreach_get("polygon_index", poly)
    tri = uv[loops.reshape(-1, 3)]
    count = np.zeros(len(me.polygons), dtype=np.int64)       # texels the rough bake covered on this face
    any_lit = np.zeros(len(me.polygons), dtype=bool)
    for i in range(n_tri):
        f = poly[i]
        if any_lit[f]:
            continue
        a, b, c = tri[i]
        x0, x1 = max(0, int(math.floor(min(a[0], b[0], c[0])))), min(size - 1, int(math.ceil(max(a[0], b[0], c[0]))))
        y0, y1 = max(0, int(math.floor(min(a[1], b[1], c[1])))), min(size - 1, int(math.ceil(max(a[1], b[1], c[1]))))
        if x1 < x0 or y1 < y0:
            continue
        ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-9:
            continue
        sgn = 1.0 if area > 0 else -1.0
        e0 = ((b[0] - a[0]) * (ys - a[1]) - (b[1] - a[1]) * (xs - a[0])) * sgn
        e1 = ((c[0] - b[0]) * (ys - b[1]) - (c[1] - b[1]) * (xs - b[0])) * sgn
        e2 = ((a[0] - c[0]) * (ys - c[1]) - (a[1] - c[1]) * (xs - c[0])) * sgn
        inside = (e0 >= 0) & (e1 >= 0) & (e2 >= 0)
        count[f] += int((inside & covered[y0:y1 + 1, x0:x1 + 1]).sum())
        if (inside & near[y0:y1 + 1, x0:x1 + 1]).any():
            any_lit[f] = True
    dead = (count >= 6) & ~any_lit
    area0 = area_of(ob)
    if dead.any():
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        kill = [bm.faces[int(i)] for i in np.nonzero(dead)[0]]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bm.to_mesh(me)
        me.update()
        bm.free()
    say(f"unlit faces {ob.name}: {int(dead.sum())} of {len(dead)} removed, {100 * (1 - area_of(ob) / max(area0, 1e-9)):.0f} % "
        f"of its area (rough bake {t:.0f} s)")


def bake_lightmap(ob, sun, size, samples, out, clean=True, reuse=None):
    """sky + lamps + all bounced light, without the sun's direct light, as a float picture (linear)"""
    sig = signature(ob.data, "lm")
    img = bake_target(ob, size)
    px = np.zeros(size * size * 4, dtype=np.float32)
    kw = dict(uv_layer="lm", margin=0)
    old = reuse[1].get("lightmaps", {}).get(ob.name, {}) if reuse else {}
    if old.get("size") == size and (reuse[0] / f"{ob.name}.npy").exists():
        same = old.get("sig") == sig
        if not same and "sig" not in old:
            # a bake from before the codes were kept: the layout is the same if the texels it lit are all
            # texels this layout uses (one quick sample shows which those are)
            bake_pass(ob, {"DIRECT"}, "IMAGE_TEXTURES", 1, **kw)
            img.pixels.foreach_get(px)
            now = (px.reshape(size, size, 4)[..., 3] > 0.5)[::-1]
            was = np.load(reuse[0] / f"{ob.name}.npy")[..., 3] > 0.5
            same = was.sum() > 0.3 * now.sum() and (was & now).sum() >= 0.9995 * was.sum()
        if same:
            if reuse[0] != out:
                shutil.copyfile(reuse[0] / f"{ob.name}.npy", out / f"{ob.name}.npy")
            bpy.data.images.remove(img)
            say(f"{ob.name}: unchanged since the earlier bake, its light is used again")
            return old["percentiles"], sig
    t1 = bake_pass(ob, {"INDIRECT"}, "IMAGE_TEXTURES", samples, **kw)
    img.pixels.foreach_get(px)
    light = px.reshape(size, size, 4)[..., :3].copy()
    used = px.reshape(size, size, 4)[..., 3] > 0.5          # the texels a surface covers
    sun.hide_render = True
    t2 = bake_pass(ob, {"DIRECT"}, "IMAGE_TEXTURES", max(16, samples // 2), **kw)
    sun.hide_render = False
    img.pixels.foreach_get(px)
    light += px.reshape(size, size, 4)[..., :3]
    light, used = light[::-1], used[::-1]    # top row first, as picture files are
    # A texel with no light at all is inside a solid (where a wall meets another): it takes its lit neighbours'
    # value, like the gaps between the pieces. Then the denoiser, which smears a little across the gaps; so the
    # gaps are filled once more from the cleaned pieces.
    valid = used & (light.sum(axis=2) > 1e-5)
    light = spread(light, valid, 8)
    if clean:
        light = spread(denoise(light), valid, 8)
    np.save(out / f"{ob.name}.npy", np.dstack([light, valid.astype(np.float32)]).astype(np.float16))
    bpy.data.images.remove(img)
    lum = light.mean(axis=2)
    lit = lum[valid]
    pct = np.percentile(lit, [50, 90, 99, 99.9]) if lit.size else [0, 0, 0, 0]
    say(f"baked {ob.name} {size}px: bounce {t1:.0f} s, sky and lamps {t2:.0f} s; {100 * used.mean():.0f} % of the "
        f"texels used, {100 * (used & ~valid).sum() / max(used.sum(), 1):.1f} % of those unlit; light median "
        f"{pct[0]:.2f}, 90 % {pct[1]:.2f}, 99 % {pct[2]:.2f}, 99.9 % {pct[3]:.2f}")
    return [float(v) for v in pct], sig


def bake_vertices(ob, sun, samples):
    """the same light per vertex; returns an (n, 3) array"""
    me = ob.data
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = 0
    n = len(me.vertices)
    buf = np.zeros(n * 4, dtype=np.float32)
    t1 = bake_pass(ob, {"INDIRECT"}, "VERTEX_COLORS", samples)
    me.color_attributes["Col"].data.foreach_get("color", buf)
    light = buf.reshape(n, 4)[:, :3].copy()
    sun.hide_render = True
    t2 = bake_pass(ob, {"DIRECT"}, "VERTEX_COLORS", samples)
    sun.hide_render = False
    me.color_attributes["Col"].data.foreach_get("color", buf)
    light += buf.reshape(n, 4)[:, :3]
    say(f"baked {ob.name} per vertex ({n} vertices): {t1:.0f} s + {t2:.0f} s; median {np.median(light.mean(axis=1)):.2f}")
    return light


def set_vertex_light(me, light):
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    rgba = np.ones((len(me.vertices), 4), dtype=np.float32)
    rgba[:, :3] = np.clip(light / VC_RANGE, 0, 1)
    attr.data.foreach_set("color", rgba.ravel())
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = 0


def probe(sun):
    """a white card high above the house, facing up: what the open sky and the sun give, in the bake's own units"""
    me = bpy.data.meshes.new("probe")
    s = 0.5
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("probe", me)
    ob.location = (6, 10, 40)
    bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.new("probe white")
    m.use_nodes = True
    me.materials.append(m)
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = attr
    buf = np.zeros(16, dtype=np.float32)
    bake_pass(ob, {"DIRECT"}, "VERTEX_COLORS", 64)
    me.color_attributes["Col"].data.foreach_get("color", buf)
    both = buf.reshape(4, 4)[:, :3].mean(axis=0)
    sun.hide_render = True
    bake_pass(ob, {"DIRECT"}, "VERTEX_COLORS", 64)
    sun.hide_render = False
    me.color_attributes["Col"].data.foreach_get("color", buf)
    sky = buf.reshape(4, 4)[:, :3].mean(axis=0)
    bpy.data.objects.remove(ob)
    return sky, both - sky


def room_probes(plan, samples):
    """A small white ball at eye height at a few spots in every room, lit by everything (the sun too): what a
    camera's light meter would read there. The website sets its exposure and white balance from it.
    Returns {floor: [[r, g, b] per room, in the plan's order]}."""
    bm = bmesh.new()
    spots = []          # (floor, room index)
    for k in ("gf", "ff"):
        y0 = plan["levels"][k]
        for i, r in enumerate(plan["floors"][k]["rooms"]):
            xs, zs = [p[0] for p in r["poly"]], [p[1] for p in r["poly"]]
            cx, cz = r["label"]
            if not bs.point_in_poly(cx, cz, r["poly"]):
                cx, cz = sum(xs) / len(xs), sum(zs) / len(zs)
            pts = [(cx, cz)]
            for qx, qz in ((min(xs), min(zs)), (min(xs), max(zs)), (max(xs), min(zs)), (max(xs), max(zs))):
                x, z = cx + (qx - cx) * 0.5, cz + (qz - cz) * 0.5
                if bs.point_in_poly(x, z, r["poly"]):
                    pts.append((x, z))
            for x, z in pts:
                made = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.07,
                                                  matrix=Matrix.Translation(bs.V(x, y0 + 5.0, z)))
                spots.append((k, i, len(made["verts"])))
    me = bpy.data.meshes.new("probes")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("probes", me)
    bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.new("probe white")
    m.use_nodes = True
    me.materials.append(m)
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = attr
    bake_pass(ob, {"DIRECT", "INDIRECT"}, "VERTEX_COLORS", samples)
    buf = np.zeros(len(me.vertices) * 4, dtype=np.float32)
    me.color_attributes["Col"].data.foreach_get("color", buf)
    light = buf.reshape(-1, 4)[:, :3]
    out = {k: [None] * len(plan["floors"][k]["rooms"]) for k in ("gf", "ff")}
    per = {}
    at = 0
    for k, i, n in spots:
        per.setdefault((k, i), []).append(light[at:at + n].mean(axis=0))
        at += n
    for (k, i), vals in per.items():
        vals.sort(key=lambda v: float(v.sum()))
        out[k][i] = [round(float(x), 4) for x in vals[len(vals) // 2]]       # the middle one: not the spot in a sunbeam
    bpy.data.objects.remove(ob)
    return out


def shade_shared(shared, sky):
    """shared models are not baked: a soft shade per vertex, darker toward the middle of the plant, lit by the sky"""
    done = set()
    for ob in shared:
        me = ob.data
        if me in done:
            continue
        done.add(me)
        co = np.zeros(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        lo, hi = co.min(axis=0), co.max(axis=0)
        c = (lo + hi) / 2
        r = np.linalg.norm((co - c) / np.maximum((hi - lo) / 2, 1e-6), axis=1) / math.sqrt(3) * 1.6
        shade = np.clip(0.25 + 0.75 * r, 0.25, 1.0)
        set_vertex_light(me, shade[:, None] * sky[None, :] * 0.7)


# ------------------------------------------------------------------------------------------------ simple materials
HERO = ("stone floor", "honed stone", "stone warm grey", "wood floor", "warm wood floor", "teak", "stone cladding")
KELVIN = {2200: (1.0, 0.45, 0.14), 2700: (1.0, 0.57, 0.26), 2800: (1.0, 0.59, 0.29), 3000: (1.0, 0.64, 0.35),
          4000: (1.0, 0.80, 0.62), 5000: (1.0, 0.91, 0.84), 6500: (1.0, 1.0, 1.0)}


def kelvin_rgb(k):
    ks = sorted(KELVIN)
    k = min(max(k, ks[0]), ks[-1])
    for a, b in zip(ks, ks[1:]):
        if a <= k <= b:
            f = (k - a) / (b - a)
            return tuple(KELVIN[a][i] * (1 - f) + KELVIN[b][i] * f for i in range(3))
    return KELVIN[ks[-1]]


def upstream(sock):
    seen, todo = [], [l.from_node for l in sock.links]
    while todo:
        n = todo.pop(0)
        if n in seen:
            continue
        seen.append(n)
        for i in n.inputs:
            todo.extend(l.from_node for l in i.links)
    return seen


def save_image(img, path):
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    return img


def small_copy(img, limit, tiles):
    """a copy of a picture no larger than limit, kept as a PNG in the tiles folder"""
    key = ("copy", img.name, limit)
    if key in CACHE:
        return CACHE[key]
    new = img.copy()
    new.name = "web " + img.name
    w, h = new.size
    f = max(w, h) / limit
    if f > 1:
        new.scale(max(1, round(w / f)), max(1, round(h / f)))
    save_image(new, tiles / (bpy.path.clean_name(new.name) + ".png"))
    CACHE[key] = new
    return new


CACHE = {}
OBJECT_TILES = {"hedge": 0.6}       # object-space patterns fine enough to repeat: the side of one square, metres


def bake_tile(mat, pu, pv, res, tiles, uv_metres=True):
    """the material's own colour over one repeat of its pattern (pu x pv metres of UV), as a picture"""
    w = res if pu >= pv else max(64, int(round(res * pu / pv / 64)) * 64)
    h = res if pv >= pu else max(64, int(round(res * pv / pu / 64)) * 64)
    me = bpy.data.meshes.new("tile")
    me.from_pydata([(0, 0, 0), (pu, 0, 0), (pu, pv, 0), (0, pv, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate([(0, 0), (pu, 0), (pu, pv), (0, pv)]):
        uv.data[i].uv = c
    bk = me.uv_layers.new(name="bake")
    for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        bk.data[i].uv = c
    uv.active_render = True
    me.materials.append(mat)
    ob = bpy.data.objects.new("tile", me)
    ob.location = (0, 0, 60)
    bpy.context.scene.collection.objects.link(ob)
    img = bpy.data.images.new("tile " + mat.name, w, h, alpha=False)
    nt = mat.node_tree
    node = nt.nodes.get("BAKE") or nt.nodes.new("ShaderNodeTexImage")
    node.name = "BAKE"
    node.image = img
    for n in nt.nodes:
        n.select = False
    node.select = True
    nt.nodes.active = node
    bake_pass(ob, {"COLOR"}, "IMAGE_TEXTURES", 4, uv_layer="bake", margin=0)
    bpy.data.objects.remove(ob)
    save_image(img, tiles / (bpy.path.clean_name(img.name) + ".png"))
    return img


def mean_colour(img):
    """the average of a picture's pixels, as they are stored"""
    px = np.zeros(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(-1, 4)[:, :3].mean(axis=0)


def mean_linear(img):
    """the average colour of an sRGB picture, as a linear colour (what a material's base colour is)"""
    px = np.zeros(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    c = px.reshape(-1, 4)[:, :3]
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).mean(axis=0)


def simple_material(mat, tiles, notes):
    """a plain glTF-friendly stand-in for one of the scene's materials"""
    name = mat.name
    new = bpy.data.materials.new("web " + name)
    new.use_nodes = True
    nt = new.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], out.inputs["Surface"])
    L = nt.links.new
    src = mat.node_tree
    p = next((n for n in src.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)

    def flat(col, rough=0.6, metal=0.0, alpha=1.0):
        b.inputs["Base Color"].default_value = (*col[:3], 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        b.inputs["Alpha"].default_value = alpha

    if p is None:
        em = next((n for n in src.nodes if n.bl_idname == "ShaderNodeEmission"), None)
        bb = next((n for n in src.nodes if n.bl_idname == "ShaderNodeBlackbody"), None)
        if name.startswith("glass"):
            flat((0.86, 0.9, 0.88), 0.03, 0.0, 0.18)
            notes[name] = "glass"
        elif name.startswith("sheer"):
            flat(bs.hexc("#E9E1D3"), 0.9, 0.0, 0.5)
            notes[name] = "sheer"
        elif em is not None:
            k = bb.inputs[0].default_value if bb else 3000
            flat((0, 0, 0), 0.5)
            b.inputs["Emission Color"].default_value = (*kelvin_rgb(k), 1)
            b.inputs["Emission Strength"].default_value = min(12.0, float(em.inputs["Strength"].default_value))
            notes[name] = "lamp"
        else:
            d = next((n for n in src.nodes if n.bl_idname == "ShaderNodeBsdfDiffuse"), None)
            flat(d.inputs[0].default_value if d else (0.7, 0.7, 0.7), 0.9)
            notes[name] = "cloth"
        return new

    def scalar(sock_name, default):
        s = p.inputs[sock_name]
        if not s.is_linked:
            return float(s.default_value)
        imgs = [n for n in upstream(s) if n.bl_idname == "ShaderNodeTexImage" and n.image]
        mult = next((n.inputs[1].default_value for n in upstream(s) if n.bl_idname == "ShaderNodeMath"
                     and n.operation == "MULTIPLY" and not n.inputs[1].is_linked), 1.0)
        if imgs and sock_name == "Roughness":
            return float(min(1.0, mean_colour(imgs[0].image)[1] * mult))
        return default

    rough, metal = scalar("Roughness", 0.6), scalar("Metallic", 0.0)
    base = p.inputs["Base Color"]
    if p.inputs["Transmission Weight"].default_value > 0.5:
        flat(base.default_value, 0.05, 0.0, 0.75)
        notes[name] = "water"
        return new
    flat(base.default_value, rough, metal)
    if not base.is_linked:
        return new
    up = upstream(base)
    images = [n for n in up if n.bl_idname == "ShaderNodeTexImage" and n.image]
    maps = [n for n in up if n.bl_idname == "ShaderNodeMapping"]
    coord = next((n for n in up if n.bl_idname == "ShaderNodeTexCoord"), None)
    own_uv = images and not coord and not name.startswith("teak")
    tex = nt.nodes.new("ShaderNodeTexImage")
    if own_uv:
        # a library model's picture on its own UVs; a flat tint (Mix multiply) becomes the colour factor
        tex.image = small_copy(images[0].image, 512, tiles)
        if maps:
            uvn = nt.nodes.new("ShaderNodeUVMap")
            mp = nt.nodes.new("ShaderNodeMapping")
            for k in ("Location", "Rotation", "Scale"):
                mp.inputs[k].default_value = maps[0].inputs[k].default_value
            L(uvn.outputs[0], mp.inputs["Vector"])
            L(mp.outputs[0], tex.inputs["Vector"])
        mix = base.links[0].from_node
        if mix.bl_idname == "ShaderNodeMix" and mix.blend_type == "MULTIPLY":
            tint = next((s.default_value for s in mix.inputs if s.type == "RGBA" and not s.is_linked), None)
            if tint is not None:
                m2 = nt.nodes.new("ShaderNodeMix")
                m2.data_type = "RGBA"
                m2.blend_type = "MULTIPLY"
                m2.inputs[0].default_value = 1.0
                L(tex.outputs["Color"], bs.Mats.sock(m2, "A", "RGBA"))
                bs.Mats.sock(m2, "B", "RGBA").default_value = tint
                L(bs.Mats.sock(m2, "Result", "RGBA", out=True), b.inputs["Base Color"])
            else:
                L(tex.outputs["Color"], b.inputs["Base Color"])
        else:
            L(tex.outputs["Color"], b.inputs["Base Color"])
        if p.inputs["Alpha"].is_linked:
            L(tex.outputs["Alpha"], b.inputs["Alpha"])
            notes[name] = "cutout"
        return new
    uses_uv = coord is None or coord.outputs["UV"].is_linked
    if not uses_uv and name in OBJECT_TILES:
        # a fine pattern in object space (hedge leaves): one square of it, repeated over the UVs (in metres)
        side = OBJECT_TILES[name]
        tex.image = bake_tile(mat, side, side, 512, tiles)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0 / side, 1.0 / side, 1.0)
        L(tc.outputs["UV"], mp.inputs["Vector"])
        L(mp.outputs[0], tex.inputs["Vector"])
        L(tex.outputs["Color"], b.inputs["Base Color"])
        return new
    if not uses_uv:
        # a large pattern in object space (quartz veins): its average colour
        img = bake_tile(mat, 1.0, 1.0, 64, tiles)
        nt.nodes.remove(tex)
        flat(mean_linear(img), rough, metal)
        bpy.data.images.remove(img)
        return new
    rot = sum(n.inputs["Rotation"].default_value[2] for n in maps)
    sx = math.prod(n.inputs["Scale"].default_value[0] for n in maps) if maps else 1.0
    sy = math.prod(n.inputs["Scale"].default_value[1] for n in maps) if maps else 1.0
    if name.startswith("teak"):
        pu, pv = 1.008, 1.92           # one mirrored run of the grain photo, sixteen 120 mm boards
    else:
        pu, pv = 1.0 / sx, 1.0 / sy
    if abs(abs(rot) - math.pi / 2) < 0.01:
        pu, pv = pv, pu
    elif abs(rot) > 0.01:
        say(f"material {name}: turned by {math.degrees(rot):.0f} deg, exported unturned")
    res = 1024 if name in HERO or name.startswith("teak") else 512
    tex.image = bake_tile(mat, pu, pv, res, tiles)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / pu, 1.0 / pv, 1.0)
    L(tc.outputs["UV"], mp.inputs["Vector"])
    L(mp.outputs[0], tex.inputs["Vector"])
    L(tex.outputs["Color"], b.inputs["Base Color"])
    # the normal map of an unturned PBR set, where it is strong enough to matter
    nm = next((n for n in upstream(p.inputs["Normal"]) if n.bl_idname == "ShaderNodeNormalMap"), None) \
        if p.inputs["Normal"].is_linked else None
    if nm is not None and abs(rot) < 0.01 and nm.inputs["Strength"].default_value >= 0.4 and not name.startswith("teak"):
        ni = next((n for n in upstream(nm.inputs["Color"]) if n.bl_idname == "ShaderNodeTexImage" and n.image), None)
        if ni is not None:
            t2 = nt.nodes.new("ShaderNodeTexImage")
            t2.image = ni.image
            t2.image.colorspace_settings.name = "Non-Color"
            n2 = nt.nodes.new("ShaderNodeNormalMap")
            n2.inputs["Strength"].default_value = min(1.5, nm.inputs["Strength"].default_value)
            mp2 = nt.nodes.new("ShaderNodeMapping")
            mp2.inputs["Scale"].default_value = (sx, sy, 1.0)
            L(tc.outputs["UV"], mp2.inputs["Vector"])
            L(mp2.outputs[0], t2.inputs["Vector"])
            L(t2.outputs["Color"], n2.inputs["Color"])
            L(n2.outputs[0], b.inputs["Normal"])
    return new


def simplify_materials(objects, tiles):
    notes, table, made = {}, {}, set()
    for ob in objects:
        for slot in ob.material_slots:
            m = slot.material
            if m is None or m in made:
                continue
            if m not in table:
                # numbered copies of one material (book 0.003, mango.002 ...) share one stand-in
                root = m.name.rsplit(".", 1)[0] if m.name.rsplit(".", 1)[-1].isdigit() else m.name
                twin = next((v for k, v in table.items() if k.name.rsplit(".", 1)[0] == root
                             and not k.node_tree.nodes.get("BAKE_KEEP") and is_flat(k) and is_flat(m)
                             and same_look(k, m)), None)
                table[m] = twin or simple_material(m, tiles, notes)
                made.add(table[m])
            slot.material = table[m]
    for old, new in table.items():
        nm = old.name
        old.name = "old " + nm
        if new.name.startswith("web "):
            new.name = nm
    say(f"materials: {len(table)} in the scene -> {len(set(table.values()))} for the website")
    return notes


def is_flat(m):
    p = next((n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    return p is not None and not p.inputs["Base Color"].is_linked


def same_look(a, b):
    pa = next(n for n in a.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    pb = next(n for n in b.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    return all(abs(x - y) < 1e-4 for x, y in zip(pa.inputs["Base Color"].default_value, pb.inputs["Base Color"].default_value)) \
        and abs(pa.inputs["Roughness"].default_value - pb.inputs["Roughness"].default_value) < 1e-4


# ------------------------------------------------------------------------------------------------ main
def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default=str(bs.ROOT / "public/plan.json"))
    ap.add_argument("--assets", default=str(bs.ROOT / "public/assets"))
    ap.add_argument("--extra", default=os.environ.get("HOUSE_EXTRA_ASSETS", ""))
    ap.add_argument("--out", required=True)
    ap.add_argument("--hour", type=float, default=8.0, help="solar time of the baked daylight (30 January)")
    ap.add_argument("--size", type=int, default=2048, help="lightmap size in pixels")
    ap.add_argument("--samples", type=int, default=192)
    ap.add_argument("--quick", action="store_true", help="512 px lightmaps, 8 samples: a fast check of every step")
    ap.add_argument("--no-bake", action="store_true", help="geometry and materials only")
    ap.add_argument("--device", default=None)
    ap.add_argument("--furniture", default="", help="furniture.glb from tools/web_furniture.cjs, for the other rooms")
    ap.add_argument("--groups", default="", help="testing: bake only these lightmaps (e.g. lm_a,lm_d), nothing else")
    ap.add_argument("--drop-unlit", default="lm_a,lm_b,lm_c,lm_d", help="groups whose enclosed faces are found with "
                    "a rough bake and removed (an empty value: none)")
    ap.add_argument("--reuse", default="", help="an earlier OUT folder: groups whose shape and lightmap layout are "
                    "unchanged take their light from it. For a small change that barely alters the light elsewhere")
    ap.add_argument("--no-denoise", action="store_true")
    ap.add_argument("--blend", default="", help="also save the prepared scene as a .blend file")
    args = ap.parse_args(argv)
    if args.quick:
        args.size, args.samples = 512, 8
    out = Path(args.out).resolve()
    tiles = out / "tiles"
    tiles.mkdir(parents=True, exist_ok=True)

    plan, M = bs.build(types.SimpleNamespace(plan=args.plan, assets=args.assets, extra=args.extra))
    sc = bpy.context.scene
    if args.furniture:
        import_web_furniture(args.furniture, M)
    room_lights(plan, M)
    sun = bs.setup_world_and_sun(sc.collection, args.hour, 30, None, 1.0)
    bs.render_settings((64, 64), args.samples, 0.0, device=args.device)
    sc.cycles.use_guiding = False
    sc.cycles.use_adaptive_sampling = False     # it stops early in dim rooms, exactly where the grain shows
    sc.cycles.use_denoising = False      # Cycles ignores it when baking; see denoise()
    d, alt, az = bs.sun_direction(args.hour, 30)

    placed = realise_instances()
    groups, shared = make_groups(placed)
    drop_hidden_faces(groups)
    sizes = {"lm_a": args.size, "lm_b": args.size, "lm_c": args.size // 2, "lm_d": args.size}
    if not args.no_bake:
        for k in args.drop_unlit.split(","):
            if k in groups and k in sizes:
                drop_unlit_faces(groups[k], sizes[k], weld=k != "lm_d", samples=8 if args.quick else 16)
    for k, size in sizes.items():
        if k in groups:
            lightmap_uv(groups[k], size, weld=k != "lm_d")

    info = dict(hour=args.hour, vc_range=VC_RANGE, lightmaps={}, shared=sorted({o.name for o in shared}),
                sun=dict(direction=[d.y, d.z, d.x], altitude=math.degrees(alt)))   # plan axes: north, up, east
    if not args.no_bake:
        sky, sunlight = probe(sun)
        info["sky"] = [float(v) for v in sky]
        info["sun"]["light"] = [float(v) for v in sunlight]        # on a level white card, as light / pi
        info["sun"]["normal_irradiance"] = [float(v) * math.pi / max(math.sin(alt), 1e-3) for v in sunlight]
        say(f"open sky on a level card {np.round(sky, 2)}, sun {np.round(sunlight, 2)}")
        only = [g for g in args.groups.split(",") if g]
        reuse = None
        if args.reuse and (Path(args.reuse) / "bake.json").exists():
            reuse = (Path(args.reuse).resolve(), json.loads((Path(args.reuse) / "bake.json").read_text()))
        for k, size in sizes.items():
            if k in groups and (not only or k in only):
                pct, sig = bake_lightmap(groups[k], sun, size, args.samples, out, clean=not args.no_denoise, reuse=reuse)
                info["lightmaps"][k] = dict(size=size, percentiles=pct, sig=sig)
        if only:
            say("test run: lightmaps only")
            return
        if "vc" in groups:
            sig = signature(groups["vc"].data)
            if reuse and reuse[1].get("vc_sig") == sig and (reuse[0] / "vc.npy").exists():
                light = np.load(reuse[0] / "vc.npy").astype(np.float32)
                say("vc: unchanged since the earlier bake, its light is used again")
            else:
                light = bake_vertices(groups["vc"], sun, max(64, args.samples * 2))
            np.save(out / "vc.npy", light.astype(np.float16))
            info["vc_sig"] = sig
            set_vertex_light(groups["vc"].data, light)
        shade_shared(shared, sky)
        info["rooms"] = room_probes(plan, max(32, args.samples))
        say("light meter: " + ", ".join(f"{plan['floors'][k]['rooms'][i]['name']} {sum(v) / 3:.2f}"
                                        for k in ("gf", "ff") for i, v in enumerate(info["rooms"][k]) if v))
    for k in ("lm_a", "lm_b", "lm_c", "lm_d", "clear", "lamps"):
        if k in groups:
            for a in list(groups[k].data.color_attributes):
                groups[k].data.color_attributes.remove(a)

    for me in {o.data for o in shared}:
        while len(me.uv_layers) > 1:
            me.uv_layers.remove(me.uv_layers[-1])
    objects = list(groups.values()) + shared
    info["materials"] = simplify_materials(objects, tiles)
    for ob in objects:
        if "lmdens" in ob.data.attributes:
            ob.data.attributes.remove(ob.data.attributes["lmdens"])
    for o in bpy.context.view_layer.objects:
        o.select_set(o in objects)
    bpy.context.view_layer.objects.active = objects[0]
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.blend).resolve()), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(out / "house.glb"), export_format="GLB", use_selection=True,
                              export_apply=False, export_yup=True, export_cameras=False, export_lights=False,
                              export_texcoords=True, export_normals=True, export_tangents=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False,
                              export_active_vertex_color_when_no_material=True,
                              export_image_format="WEBP", export_image_quality=82,
                              export_meshopt_compression_enable=True)
    info["glb_mb"] = round((out / "house.glb").stat().st_size / 1e6, 2)
    info["triangles"] = {o.name: tris(o.data) for o in objects}
    (out / "bake.json").write_text(json.dumps(info, indent=1))
    say(f"wrote {out / 'house.glb'} ({info['glb_mb']} MB) and bake.json")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
