#!/usr/bin/env python3
"""Sri Afsar Residence in Blender (Cycles): the house built from public/plan.json, styled ("modern, wood + stone"),
lit by a physical sun and sky, and rendered as proof stills.

Run with Blender's Python module (pip install bpy==5.2.5 shapely into a Python 3.13 venv) or inside Blender 5.2
(shapely installed into Blender's Python):

    python tools/blender/build_scene.py --shot living --res 960x540 --samples 64 --out OUT
    python tools/blender/build_scene.py --shot front  --res 1920x1080 --samples 256 --out OUT --blend OUT/house.blend
    blender -b -P tools/blender/build_scene.py -- --shot front ...

Extra CC0 assets (Poly Haven) come from tools/blender/fetch_assets.py (--extra <its cache dir>).

Geometry is a port of the web app (src/structure.js, fixtures.js, env.js, furniture.js), so every dimension matches:
plan units are feet, plan x = north, plan z = east (toward the road), y up. Blender gets metres with
X = east (road side), Y = north, Z = up:  (x, y, z)_plan  ->  (z, x, y) * 0.3048.
Everything that is not on the architect's drawings (furniture, finishes, lights, trees, the car) is a design
suggestion, listed in DESIGN_NOTES at the end of this file.
"""
import argparse
import json
import math
import os
import sys
import time
import warnings
from pathlib import Path

import bpy  # noqa: I001 (bpy first: it provides bmesh and mathutils)
import bmesh
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

warnings.filterwarnings("ignore", category=DeprecationWarning)

ROOT = Path(__file__).resolve().parents[2]
FT = 0.3048
R = math.pi / 2


def hexc(h):
    """sRGB hex -> linear RGB tuple (Blender colour inputs are scene-linear)"""
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)


def V(x, y, z):
    """plan feet (x north, y up, z east) -> Blender metres (X east, Y north, Z up)"""
    return Vector((z * FT, x * FT, y * FT))


# ====================================================================================================== materials
class Mats:
    def __init__(self, tex_dir, extra_dir):
        self.tex = Path(tex_dir)
        self.extra = Path(extra_dir) if extra_dir else None
        self.cache = {}
        self.images = {}

    def image(self, path, color=True):
        key = (str(path), color)
        if key not in self.images:
            img = bpy.data.images.load(str(path), check_existing=True)
            if not color:
                img.colorspace_settings.name = "Non-Color"
            self.images[key] = img
        return self.images[key]

    def __getattr__(self, name):
        if name.startswith("_") or name in ("tex", "extra", "cache", "images"):
            raise AttributeError(name)
        if name not in self.cache:
            self.cache[name] = getattr(self, "make_" + name)()
        return self.cache[name]

    # ---- node helpers
    @staticmethod
    def new(name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        return m, nt, out

    @staticmethod
    def sock(node, name, kind=None, out=False):
        for s in (node.outputs if out else node.inputs):
            if s.name == name and (kind is None or s.type == kind):
                return s
        raise KeyError(f"{node.bl_idname} has no {'output' if out else 'input'} {name} {kind}")

    def principled(self, name, color=(0.8, 0.8, 0.8), rough=0.5, metal=0.0, **kw):
        m, nt, out = self.new(name)
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        b.inputs["Base Color"].default_value = (*color, 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        for k, v in kw.items():
            b.inputs[k].default_value = v
        nt.links.new(b.outputs[0], out.inputs["Surface"])
        return m, nt, b

    def mapping(self, nt, size, rot=0.0, aspect=1.0, offset=(0, 0)):
        """UVs (metres) turned by rot, then scaled so one texture repeat is size x size*aspect metres"""
        tc = nt.nodes.new("ShaderNodeTexCoord")
        r = nt.nodes.new("ShaderNodeMapping")
        r.inputs["Rotation"].default_value = (0, 0, rot)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / size, 1 / (size * aspect), 1)
        mp.inputs["Location"].default_value = (offset[0], offset[1], 0)
        nt.links.new(tc.outputs["UV"], r.inputs["Vector"])
        nt.links.new(r.outputs[0], mp.inputs["Vector"])
        return mp

    def pbr(self, name, folder, size, tint=(1, 1, 1), rough=None, rough_mult=1.0, normal=1.0, rot=0.0, ao=0.6,
            aspect=1.0, base=None, coat=0.0, sheen=0.0, maps=("diff", "nor", "arm"), spec=0.5, remap=None,
            diff_file="diff.jpg"):
        """A Poly Haven set (diff, nor (OpenGL), arm = AO/roughness/metal) mapped in metres on the mesh's UVs."""
        folder = Path(folder)
        m, nt, b = self.principled(name)
        mp = self.mapping(nt, size, rot, aspect)
        L = nt.links.new
        if "diff" in maps and base is None:
            d = nt.nodes.new("ShaderNodeTexImage")
            d.image = self.image(folder / diff_file)
            L(mp.outputs[0], d.inputs[0])
            col = d.outputs["Color"]
            if remap:
                # the map's own light and dark, re-coloured between two brief colours (keeps the texture's detail)
                bw = nt.nodes.new("ShaderNodeRGBToBW")
                L(col, bw.inputs[0])
                ramp = nt.nodes.new("ShaderNodeValToRGB")
                lo, hi, p0, p1 = remap
                ramp.color_ramp.elements[0].position = p0
                ramp.color_ramp.elements[0].color = (*hexc(lo), 1)
                ramp.color_ramp.elements[1].position = p1
                ramp.color_ramp.elements[1].color = (*hexc(hi), 1)
                L(bw.outputs[0], ramp.inputs[0])
                col = ramp.outputs[0]
            elif tint != (1, 1, 1):
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                mix.blend_type = "MULTIPLY"
                mix.inputs[0].default_value = 1.0
                L(col, self.sock(mix, "A", "RGBA"))
                self.sock(mix, "B", "RGBA").default_value = (*tint, 1)
                col = self.sock(mix, "Result", "RGBA", out=True)
        else:
            col = None
        if "arm" in maps:
            a = nt.nodes.new("ShaderNodeTexImage")
            a.image = self.image(folder / "arm.jpg", color=False)
            L(mp.outputs[0], a.inputs[0])
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            L(a.outputs["Color"], sep.inputs[0])
            if rough is None:
                mul = nt.nodes.new("ShaderNodeMath")
                mul.operation = "MULTIPLY"
                mul.use_clamp = True
                L(sep.outputs["Green"], mul.inputs[0])
                mul.inputs[1].default_value = rough_mult
                L(mul.outputs[0], b.inputs["Roughness"])
            if col is not None and ao > 0:
                # ambient occlusion from the map, softened
                aom = nt.nodes.new("ShaderNodeMix")
                aom.data_type = "RGBA"
                aom.blend_type = "MULTIPLY"
                aom.inputs[0].default_value = ao
                L(col, self.sock(aom, "A", "RGBA"))
                L(sep.outputs["Red"], self.sock(aom, "B", "RGBA"))
                col = self.sock(aom, "Result", "RGBA", out=True)
        if rough is not None:
            b.inputs["Roughness"].default_value = rough
        if col is not None:
            L(col, b.inputs["Base Color"])
        elif base is not None:
            b.inputs["Base Color"].default_value = (*base, 1)
        if "nor" in maps and normal > 0:
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = self.image(folder / "nor.jpg", color=False)
            L(mp.outputs[0], n.inputs[0])
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = normal
            L(n.outputs["Color"], nm.inputs["Color"])
            L(nm.outputs[0], b.inputs["Normal"])
            if coat:
                L(nm.outputs[0], b.inputs["Coat Normal"]) if False else None
        if coat:
            b.inputs["Coat Weight"].default_value = coat
            b.inputs["Coat Roughness"].default_value = 0.08
        if sheen:
            b.inputs["Sheen Weight"].default_value = sheen
            b.inputs["Sheen Roughness"].default_value = 0.4
        b.inputs["Specular IOR Level"].default_value = spec
        return m

    def T(self, sub):
        return self.tex / sub

    def X(self, sub):
        return self.extra / "tex" / sub

    def plaster_like(self, name, color, rough=0.9, normal=0.15, size=2.0):
        return self.pbr(name, self.T("plastered_wall_04"), size, base=color, rough=rough, normal=normal,
                        maps=("nor",))

    # ---- walls
    def make_plaster(self):    # inside walls: light warm beige (owner, round 2)
        return self.plaster_like("plaster light beige", hexc("#E8DCCA"), rough=0.92, normal=0.12)

    def make_paint(self):      # outside: warm-white textured paint
        return self.plaster_like("paint (outside)", hexc("#E8E1D4"), rough=0.88, normal=0.45, size=1.2)

    def make_paintWarm(self):
        return self.plaster_like("paint warm grey", hexc("#B9AE9C"), rough=0.88, normal=0.45, size=1.2)

    def make_ceiling(self):
        return self.plaster_like("ceiling", hexc("#F4EFE6"), rough=0.95, normal=0.05)

    def make_stone(self):      # dry-stack ledgestone, warm grey-brown
        return self.pbr("stone cladding", self.T("castle_wall_slates"), 1.3, normal=1.6,
                        remap=("#4E463C", "#C4B69E", 0.04, 0.42), ao=0.8)

    def make_plinth(self):
        return self.pbr("plinth stone", self.T("castle_wall_slates"), 1.0, normal=1.4,
                        remap=("#3A3631", "#8C8478", 0.04, 0.42))

    def teak_mat(self, name, rot, grooves=False):
        """the yard's teak face photo (1024 x 405 px) at real size (0.7 m of grain per repeat, 0.28 m across),
        re-coloured to oiled golden-brown heartwood (#9A6A3E), satin. Laid as 120 mm boards: each board takes the
        photo from its own random place and tone, so nothing tiles; `grooves` adds the joints of board cladding."""
        m, nt, b = self.principled(name, rough=0.5)
        L = nt.links.new
        tc = nt.nodes.new("ShaderNodeTexCoord")
        r = nt.nodes.new("ShaderNodeMapping")
        r.inputs["Rotation"].default_value = (0, 0, rot)
        L(tc.outputs["UV"], r.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        L(r.outputs[0], sep.inputs[0])

        def math(op, a, bval=None, clamp=False):
            n = nt.nodes.new("ShaderNodeMath")
            n.operation = op
            n.use_clamp = clamp
            for i, v in enumerate((a, bval)):
                if v is None:
                    continue
                if isinstance(v, (int, float)):
                    n.inputs[i].default_value = v
                else:
                    L(v, n.inputs[i])
            return n.outputs[0]

        bw = 0.12
        k = math("FLOOR", math("DIVIDE", sep.outputs["Y"], bw))
        wn = nt.nodes.new("ShaderNodeTexWhiteNoise")
        wn.noise_dimensions = "1D"
        L(k, wn.inputs["W"])
        wn2 = nt.nodes.new("ShaderNodeTexWhiteNoise")
        wn2.noise_dimensions = "1D"
        L(math("ADD", k, 17.31), wn2.inputs["W"])
        rnd, rnd2 = wn.outputs["Value"], wn2.outputs["Value"]
        cx = math("ADD", sep.outputs["X"], math("MULTIPLY", rnd, 3.7))
        cy = math("ADD", sep.outputs["Y"], math("MULTIPLY", rnd2, 0.16))
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        # only the photo's straight-grained band (x 0.22-0.58 of the width) is used, mirrored back and forth,
        # so the two knots never show and never repeat
        L(math("ADD", math("PINGPONG", math("DIVIDE", cx, 1.4), 0.36), 0.22), comb.inputs["X"])
        L(math("DIVIDE", cy, 0.7 * 405 / 1024), comb.inputs["Y"])
        d = nt.nodes.new("ShaderNodeTexImage")
        d.image = self.image(self.T("teak") / "teak-face.jpg")
        d.extension = "MIRROR"          # the photo is not tileable: mirrored repeats have no seam
        L(comb.outputs[0], d.inputs[0])
        bw_node = nt.nodes.new("ShaderNodeRGBToBW")
        L(d.outputs["Color"], bw_node.inputs[0])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.18
        ramp.color_ramp.elements[0].color = (*hexc("#553620"), 1)
        ramp.color_ramp.elements[1].position = 0.74
        ramp.color_ramp.elements[1].color = (*hexc("#AD845C"), 1)
        L(bw_node.outputs[0], ramp.inputs[0])
        tone = nt.nodes.new("ShaderNodeMix")
        tone.data_type = "RGBA"
        tone.blend_type = "MULTIPLY"
        L(math("MULTIPLY_ADD", rnd2, 0.3), tone.inputs[0]) if False else None
        tone.inputs[0].default_value = 1.0
        L(ramp.outputs[0], self.sock(tone, "A", "RGBA"))
        tv = nt.nodes.new("ShaderNodeCombineColor")
        f = math("ADD", math("MULTIPLY", rnd2, 0.25), 0.7 if grooves else 0.82)
        for ch in ("Red", "Green", "Blue"):
            L(f, tv.inputs[ch])
        L(tv.outputs[0], self.sock(tone, "B", "RGBA"))
        col = self.sock(tone, "Result", "RGBA", out=True)
        if grooves:
            fr = math("FRACT", math("DIVIDE", sep.outputs["Y"], bw))
            g = math("LESS_THAN", fr, 0.035)
            dark = nt.nodes.new("ShaderNodeMix")
            dark.data_type = "RGBA"
            L(g, dark.inputs[0])
            L(col, self.sock(dark, "A", "RGBA"))
            self.sock(dark, "B", "RGBA").default_value = (*hexc("#2A1C12"), 1)
            col = self.sock(dark, "Result", "RGBA", out=True)
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.6
            bump.inputs["Distance"].default_value = 0.004
            L(math("SUBTRACT", 1.0, g), bump.inputs["Height"])
            L(bump.outputs[0], b.inputs["Normal"])
        L(col, b.inputs["Base Color"])
        return m

    def make_teak(self):
        return self.teak_mat("teak", 0.0)

    def make_teakClad(self):   # grain up the wall
        return self.teak_mat("teak vertical", R)

    def make_teakBoards(self):  # facade cladding: vertical 120 mm boards with joints
        return self.teak_mat("teak cladding boards", R, grooves=True)

    def make_coping(self):     # light concrete coping on wall tops
        return self.principled("coping", hexc("#BDB4A6"), 0.75)[0]

    def make_bathWall(self):
        return self.pbr("bathroom wall tiles", self.T("floor_tiles_09"), 0.9, tint=(0.95, 0.94, 0.92))

    # ---- floors
    def make_wood(self):
        return self.pbr("wood floor", self.T("laminate_floor_02"), 1.8, rough_mult=0.8)

    def make_woodWarm(self):
        return self.pbr("warm wood floor", self.T("laminate_floor_03"), 1.8, rough_mult=0.8)

    def make_marble(self):     # large-format honed beige stone (#D8CCBA), soft reflections
        return self.pbr("stone floor", self.T("marble_01"), 3.4, rough=0.3, normal=0.4, ao=0.3,
                        remap=("#B5A790", "#E6DCCB", 0.27, 0.44))

    def make_granite(self):
        return self.pbr("granite", self.T("granite_tile"), 1.2, tint=(0.75, 0.72, 0.7), rough_mult=0.6)

    def make_bath(self):
        return self.pbr("bathroom tiles", self.T("floor_tiles_09"), 0.9)

    def make_kitchen(self):
        return self.pbr("kitchen tiles", self.T("floor_tiles_02"), 1.5)

    def make_stoneOut(self):
        return self.pbr("outdoor tiles", self.T("floor_tiles_04"), 1.8, tint=(0.85, 0.82, 0.78))

    def make_pavers(self):
        return self.pbr("pavers", self.T("patterned_brick_floor"), 1.8, tint=(0.8, 0.78, 0.76))

    def make_lawn(self):
        return self.pbr("lawn", self.T("leafy_grass"), 1.6, tint=(0.62, 0.78, 0.42), normal=1.0)

    def make_pebble(self):
        return self.pbr("pebbles", self.T("pebble_cemented_floor"), 1.2)

    def make_concrete(self):
        return self.pbr("concrete", self.T("concrete_floor_02"), 3.0, tint=(0.92, 0.9, 0.87), normal=0.6)

    def make_roofTile(self):
        return self.pbr("roof tiles", self.T("floor_tiles_04"), 1.2, tint=(0.95, 0.93, 0.9))

    def make_asphalt(self):
        return self.pbr("road", self.T("asphalt_02"), 5.0, tint=(0.55, 0.55, 0.55), normal=0.8)

    def make_deck(self):
        return self.pbr("pool deck", self.T("wood_floor_deck"), 1.5)

    def make_rubber(self):
        return self.principled("gym rubber floor", (0.04, 0.045, 0.05), 0.95)[0]

    def make_soil(self):
        return self.pbr("soil", self.T("pebble_cemented_floor"), 0.8, tint=(0.35, 0.25, 0.18), rough=0.95)

    def make_poolTile(self):
        return self.pbr("pool tiles", self.T("floor_tiles_09"), 0.6, tint=(0.55, 0.85, 0.92))

    # ---- glass, metal, water
    def make_glass(self):
        """Thin architectural glass: Fresnel reflection over a clear see-through layer, no refraction offset.
        Shadow rays pass (so the sun comes through as direct light, without caustic noise)."""
        m, nt, out = self.new("glass")
        L = nt.links.new
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        tr.inputs[0].default_value = (0.86, 0.9, 0.88, 1)
        gl = nt.nodes.new("ShaderNodeBsdfGlossy")
        gl.inputs["Roughness"].default_value = 0.0
        fr = nt.nodes.new("ShaderNodeLayerWeight")
        fr.inputs["Blend"].default_value = 0.12
        mix = nt.nodes.new("ShaderNodeMixShader")
        L(fr.outputs["Fresnel"], mix.inputs[0])
        L(tr.outputs[0], mix.inputs[1])
        L(gl.outputs[0], mix.inputs[2])
        lp = nt.nodes.new("ShaderNodeLightPath")
        mix2 = nt.nodes.new("ShaderNodeMixShader")
        L(lp.outputs["Is Shadow Ray"], mix2.inputs[0])
        L(mix.outputs[0], mix2.inputs[1])
        tr2 = nt.nodes.new("ShaderNodeBsdfTransparent")
        tr2.inputs[0].default_value = (0.9, 0.93, 0.92, 1)
        L(tr2.outputs[0], mix2.inputs[2])
        L(mix2.outputs[0], out.inputs["Surface"])
        m.blend_method = "BLEND" if hasattr(m, "blend_method") else None
        return m

    def make_frame(self):
        return self.principled("black aluminium", (0.035, 0.035, 0.038), 0.35, 0.7)[0]

    def make_steel(self):
        return self.principled("brushed steel", (0.62, 0.62, 0.6), 0.28, 1.0)[0]

    def make_water(self):
        m, nt, out = self.new("water")
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        b.inputs["Base Color"].default_value = (0.2, 0.55, 0.6, 1)
        b.inputs["Roughness"].default_value = 0.02
        b.inputs["Transmission Weight"].default_value = 1.0
        b.inputs["IOR"].default_value = 1.333
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 3.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.15
        nt.links.new(nz.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs[0], b.inputs["Normal"])
        nt.links.new(b.outputs[0], out.inputs["Surface"])
        return m

    # ---- furniture basics
    def cloth(self, name, color, folder="cotton_jersey", size=0.5, normal=0.6, sheen=0.5, rough=0.85):
        f = self.X(folder) if self.extra and self.X(folder).exists() else None
        if f is None:
            return self.principled(name, color, rough, **{"Sheen Weight": sheen})[0]
        return self.pbr(name, f, size, base=color, rough=rough, normal=normal, sheen=sheen, maps=("nor",))

    def make_fabric(self):
        return self.cloth("fabric oatmeal", (0.55, 0.49, 0.41))

    def make_fabricDark(self):
        return self.cloth("fabric charcoal", (0.09, 0.09, 0.09))

    def make_linen(self):
        return self.cloth("bed linen", (0.8, 0.78, 0.74), folder="rough_linen", size=0.4)

    def make_counter(self):
        return self.pbr("counter granite", self.T("granite_tile"), 1.0, tint=(0.35, 0.34, 0.33), rough_mult=0.4)

    def make_white(self):
        return self.principled("white ceramic", (0.86, 0.86, 0.84), 0.15, **{"Coat Weight": 0.5})[0]

    def make_black(self):
        return self.principled("black", (0.012, 0.012, 0.012), 0.35)[0]

    def make_leaf(self):
        return self.principled("leaf", (0.06, 0.16, 0.04), 0.6, **{"Subsurface Weight": 0.0})[0]

    def make_pot(self):
        return self.principled("clay pot", (0.36, 0.22, 0.15), 0.8)[0]

    # ---- styling materials
    def make_sofa(self):       # oatmeal boucle #CFC3B0
        return self.cloth("sofa boucle", hexc("#C9BCA8"), folder="curly_teddy_natural", size=0.22, normal=0.9, sheen=0.5,
                          rough=0.95)

    def make_rug(self):        # wool rug #DDD3BE
        return self.cloth("rug wool", hexc("#D6CCB6"), folder="poly_wool_herringbone", size=0.5, normal=1.2,
                          sheen=0.4, rough=0.97)

    def make_velvetOchre(self):    # cognac accent
        return self.cloth("velvet cognac", hexc("#8A4B2A"), folder="velour_velvet", size=0.4, normal=0.5, sheen=0.8,
                          rough=0.7)

    def make_velvetOlive(self):
        return self.cloth("velvet olive", hexc("#5E6A45"), folder="velour_velvet", size=0.4, normal=0.5,
                          sheen=0.8, rough=0.7)

    def make_teddy(self):
        return self.cloth("boucle cream", hexc("#E2D9C8"), folder="curly_teddy_natural", size=0.2, normal=1.2,
                          sheen=0.6, rough=0.95)

    def make_knit(self):
        return self.cloth("knit throw", hexc("#B7A68C"), folder="waffle_pique_cotton", size=0.2, normal=1.4,
                          sheen=0.4, rough=0.95)

    def make_drape(self):      # taupe linen #6B5A48
        return self.cloth("drapes taupe", hexc("#6B5A48"), folder="rough_linen", size=0.5, normal=0.7, sheen=0.5,
                          rough=0.9)

    def make_sheer(self):
        """Sheer white voile: translucent, partly see-through; lets light through to the room."""
        m, nt, out = self.new("sheer voile")
        L = nt.links.new
        tl = nt.nodes.new("ShaderNodeBsdfTranslucent")
        tl.inputs[0].default_value = (*hexc("#E9E1D3"), 1)
        df = nt.nodes.new("ShaderNodeBsdfDiffuse")
        df.inputs[0].default_value = (*hexc("#E9E1D3"), 1)
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        m1 = nt.nodes.new("ShaderNodeMixShader")
        m1.inputs[0].default_value = 0.45
        L(df.outputs[0], m1.inputs[1])
        L(tl.outputs[0], m1.inputs[2])
        m2 = nt.nodes.new("ShaderNodeMixShader")
        m2.inputs[0].default_value = 0.62    # 62 % open weave
        L(m1.outputs[0], m2.inputs[1])
        L(tr.outputs[0], m2.inputs[2])
        L(m2.outputs[0], out.inputs["Surface"])
        return m

    def make_marbleWarm(self):
        """warm grey honed stone slabs for the TV wall (the limestone photo, re-coloured, large format)"""
        return self.pbr("stone warm grey", self.T("marble_01"), 2.6, rough=0.28, normal=0.5, ao=0.3, coat=0.15,
                        remap=("#8A8378", "#BDB6AA", 0.27, 0.44))

    def make_sage(self):       # the trend accent: muted grey-green paint (#9AA58A)
        return self.plaster_like("sage paint", hexc("#9AA58A"), rough=0.88, normal=0.12)

    def make_sageVelvet(self):
        return self.cloth("sage velvet", hexc("#7E8A70"), folder="velour_velvet", size=0.45, normal=0.4, sheen=0.5,
                          rough=0.8)

    def make_sageBoucle(self):
        return self.cloth("sage boucle", hexc("#9AA58A"), folder="curly_teddy_natural", size=0.2, normal=1.0, sheen=0.5,
                          rough=0.95)

    def make_sageShutter(self):    # satin lacquered kitchen shutters
        return self.principled("sage shutters", hexc("#97A287"), 0.38, **{"Coat Weight": 0.15, "Coat Roughness": 0.3})[0]

    def make_terracotta(self):
        return self.cloth("terracotta linen", hexc("#A65A3A"), folder="rough_linen", size=0.35, normal=0.7, sheen=0.4,
                          rough=0.9)

    def make_beigeLinen(self):
        return self.cloth("beige linen", hexc("#CDBFA8"), folder="rough_linen", size=0.35, normal=0.7, sheen=0.4, rough=0.9)

    def make_ivoryBoucle(self):
        return self.cloth("ivory boucle", hexc("#E6DCCB"), folder="curly_teddy_natural", size=0.2, normal=1.1, sheen=0.5,
                          rough=0.95)

    def make_bedLinen(self):
        return self.cloth("bed linen white", hexc("#EEE8DE"), folder="rough_linen", size=0.3, normal=0.5, sheen=0.3,
                          rough=0.9)

    def make_rugTaupe(self):   # a mid-taupe wool rug that reads against the light stone floor
        return self.cloth("rug taupe", hexc("#8E8172"), folder="poly_wool_herringbone", size=0.45, normal=1.3, sheen=0.4,
                          rough=0.97)

    def make_rugBorder(self):
        return self.cloth("rug border", hexc("#E3D9C7"), folder="poly_wool_herringbone", size=0.45, normal=1.0, sheen=0.4,
                          rough=0.97)

    def make_rugIvory(self):
        return self.cloth("rug ivory", hexc("#DDD2BF"), folder="curly_teddy_natural", size=0.3, normal=1.2, sheen=0.3,
                          rough=0.97)

    def make_quartz(self):
        """light warm quartz with faint veins, honed-satin (island top, counters, backsplash)"""
        m, nt, b = self.principled("quartz", hexc("#E2DCD2"), 0.22)
        L = nt.links.new
        tc = nt.nodes.new("ShaderNodeTexCoord")
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.inputs["Scale"].default_value = 0.8
        wave.inputs["Distortion"].default_value = 18.0
        wave.inputs["Detail"].default_value = 6.0
        L(tc.outputs["Object"], wave.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (*hexc("#B8B0A4"), 1)
        ramp.color_ramp.elements[1].position = 0.035
        ramp.color_ramp.elements[1].color = (*hexc("#E2DCD2"), 1)
        L(wave.outputs["Fac"], ramp.inputs[0])
        L(ramp.outputs[0], b.inputs["Base Color"])
        b.inputs["Coat Weight"].default_value = 0.2
        b.inputs["Coat Roughness"].default_value = 0.12
        return m

    def make_travertine(self):     # honed grey-beige stone #8E887A
        return self.pbr("honed stone", self.T("marble_01"), 1.2, rough=0.42, normal=0.8,
                        remap=("#7A7366", "#A49D8E", 0.27, 0.44))

    def make_screen(self):
        return self.principled("tv screen", (0.004, 0.004, 0.005), 0.08, **{"Coat Weight": 1.0,
                                                                           "Coat Roughness": 0.02})[0]

    def make_brass(self):
        return self.principled("brushed brass", (0.75, 0.55, 0.3), 0.3, 1.0)[0]

    def make_ceramicW(self):
        return self.principled("matte ceramic", (0.75, 0.72, 0.66), 0.55)[0]

    def make_ceramicT(self):
        return self.principled("terracotta", (0.42, 0.2, 0.1), 0.75)[0]

    def make_potStone(self):
        return self.pbr("stone pot", self.T("concrete_floor_02"), 0.8, tint=(0.62, 0.58, 0.52), normal=1.0)

    def make_paper(self):
        return self.principled("book pages", (0.8, 0.77, 0.7), 0.8)[0]

    def make_carPaint(self):
        return self.principled("car paint", (0.03, 0.06, 0.12), 0.25, 0.6,
                               **{"Coat Weight": 1.0, "Coat Roughness": 0.03})[0]

    def make_tyre(self):
        return self.principled("tyre", (0.015, 0.015, 0.015), 0.75)[0]

    def make_tint(self):       # tinted car glass
        m, nt, b = self.principled("tinted glass", (0.01, 0.012, 0.014), 0.03, **{"Coat Weight": 1.0,
                                                                                    "Coat Roughness": 0.0})
        return m

    def make_chrome(self):
        return self.principled("chrome", (0.8, 0.8, 0.8), 0.08, 1.0)[0]

    def make_hedge(self):
        m, nt, b = self.principled("hedge", (0.05, 0.12, 0.03), 0.6)
        L = nt.links.new
        tc = nt.nodes.new("ShaderNodeTexCoord")
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 60.0
        L(tc.outputs["Object"], vor.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.02, 0.06, 0.012, 1)
        ramp.color_ramp.elements[1].color = (0.12, 0.22, 0.05, 1)
        L(vor.outputs["Distance"], ramp.inputs[0])
        L(ramp.outputs[0], b.inputs["Base Color"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.9
        L(vor.outputs["Distance"], bump.inputs["Height"])
        L(bump.outputs[0], b.inputs["Normal"])
        b.inputs["Subsurface Weight"].default_value = 0.2
        return m

    def make_grass(self):
        m, nt, b = self.principled("grass blades", (0.09, 0.2, 0.04), 0.55)
        b.inputs["Subsurface Weight"].default_value = 0.1
        nt.nodes.new("ShaderNodeHairInfo")
        return m

    def make_flowerW(self):
        return self.principled("white petals", (0.85, 0.83, 0.78), 0.5, **{"Subsurface Weight": 0.3})[0]

    def make_stem(self):
        return self.principled("stem", (0.12, 0.16, 0.05), 0.6)[0]

    def art(self, name, colors, seed=0.0, scale=6.0, tilt=0.18, axis="Y"):
        """an abstract canvas in the house palette: soft-edged colour fields (UV 0..1 over the canvas)"""
        m, nt, b = self.principled(name, rough=0.85)
        L = nt.links.new
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        L(tc.outputs["UV"], sep.inputs[0])
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.noise_dimensions = "4D"
        nz.inputs["W"].default_value = seed
        nz.inputs["Scale"].default_value = scale
        nz.inputs["Detail"].default_value = 8.0
        L(tc.outputs["UV"], nz.inputs["Vector"])
        add = nt.nodes.new("ShaderNodeMath")
        add.operation = "MULTIPLY_ADD"
        L(nz.outputs["Fac"], add.inputs[0])
        add.inputs[1].default_value = tilt
        L(sep.outputs[axis], add.inputs[2])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        cr.interpolation = "CONSTANT"
        for i, (pos, hx) in enumerate(colors):
            e = cr.elements[i] if i < 2 else cr.elements.new(pos)
            e.position = pos
            e.color = (*hexc(hx), 1)
        L(add.outputs[0], ramp.inputs[0])
        L(ramp.outputs[0], b.inputs["Base Color"])
        return m

    def make_canvasArt(self):      # warm neutrals with a terracotta and a sage field
        return self.art("art canvas", [(0.0, "#3B3530"), (0.36, "#A0623F"), (0.5, "#D9CBB4"), (0.72, "#8F9A84"),
                                       (0.86, "#E6DCCB")])

    def make_canvasArt2(self):
        return self.art("art canvas 2", [(0.0, "#E9E0D0"), (0.42, "#C9B79C"), (0.6, "#6B5A48"), (0.7, "#E9E0D0"),
                                         (0.9, "#9AA58A")], seed=3.7, scale=3.0, tilt=0.6, axis="X")

    def make_canvasArt3(self):
        return self.art("art canvas 3", [(0.0, "#DCCFBB"), (0.3, "#B9A88E"), (0.55, "#ECE4D6"), (0.75, "#A65A3A"),
                                         (0.8, "#ECE4D6")], seed=7.1, scale=2.2, tilt=0.4)

    def emit(self, name, kelvin=2700, strength=10.0, visible_color=None):
        m, nt, out = self.new(name)
        bb = nt.nodes.new("ShaderNodeBlackbody")
        bb.inputs[0].default_value = kelvin
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = strength
        nt.links.new(bb.outputs[0], em.inputs["Color"])
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        return m

    def make_opal(self):
        """Opal glass globe, lit from inside: emission seen through a glossy shell."""
        m, nt, out = self.new("opal globe")
        bb = nt.nodes.new("ShaderNodeBlackbody")
        bb.inputs[0].default_value = 2800
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 15.0
        nt.links.new(bb.outputs[0], em.inputs["Color"])
        gl = nt.nodes.new("ShaderNodeBsdfGlossy")
        gl.inputs["Roughness"].default_value = 0.05
        fr = nt.nodes.new("ShaderNodeLayerWeight")
        fr.inputs["Blend"].default_value = 0.1
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(fr.outputs["Fresnel"], mix.inputs[0])
        nt.links.new(em.outputs[0], mix.inputs[1])
        nt.links.new(gl.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        return m

    def make_led(self):
        return self.emit("LED strip 3000K", 3000, 90.0)

    def make_lampshade(self):
        m, nt, out = self.new("linen lampshade")
        tl = nt.nodes.new("ShaderNodeBsdfTranslucent")
        tl.inputs[0].default_value = (0.85, 0.75, 0.6, 1)
        df = nt.nodes.new("ShaderNodeBsdfDiffuse")
        df.inputs[0].default_value = (0.75, 0.7, 0.62, 1)
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = 0.5
        nt.links.new(df.outputs[0], mix.inputs[1])
        nt.links.new(tl.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        return m


# ====================================================================================================== mesh building
class MB:
    """Collects plan-space boxes, quads and slabs into one mesh object with a material per face."""

    def __init__(self, name, coll):
        self.name, self.coll = name, coll
        self.verts, self.faces, self.fmat, self.mats = [], [], [], []

    def mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def poly(self, pts, mat):
        base = len(self.verts)
        self.verts += [V(*p) for p in pts]
        self.faces.append(tuple(range(base, base + len(pts))))
        self.fmat.append(self.mi(mat))

    def box(self, x1, y1, z1, x2, y2, z2, mats, xf=None):
        """axis-aligned plan box; mats = one material or 6 (+x, -x, +y, -y, +z, -z); xf maps plan points"""
        if x2 - x1 < 1e-4 or y2 - y1 < 1e-4 or z2 - z1 < 1e-4:
            return
        if not isinstance(mats, (list, tuple)):
            mats = [mats] * 6
        f = xf or (lambda p: p)
        faces = [
            [(x2, y1, z2), (x2, y1, z1), (x2, y2, z1), (x2, y2, z2)],
            [(x1, y1, z1), (x1, y1, z2), (x1, y2, z2), (x1, y2, z1)],
            [(x1, y2, z2), (x2, y2, z2), (x2, y2, z1), (x1, y2, z1)],
            [(x1, y1, z1), (x2, y1, z1), (x2, y1, z2), (x1, y1, z2)],
            [(x1, y1, z2), (x2, y1, z2), (x2, y2, z2), (x1, y2, z2)],
            [(x2, y1, z1), (x1, y1, z1), (x1, y2, z1), (x2, y2, z1)],
        ]
        for pts, m in zip(faces, mats):
            if m is None:
                continue
            self.poly([f(p) for p in pts], m)

    def slab(self, outer, holes, y0, y1, mats):
        """polygon (plan x, z) with holes from y0 to y1; mats = (top, bottom, sides)"""
        rings = [clean_ring(outer)] + [clean_ring(h) for h in (holes or [])]
        rings = [r for r in rings if len(r) >= 3]
        pts = [p for r in rings for p in r]
        tris = tessellate_polygon([[Vector((x, z, 0)) for x, z in r] for r in rings])
        top, bot, side = mats
        for a, b, c in tris:
            A, B, C = pts[a], pts[b], pts[c]
            ny = (B[1] - A[1]) * (C[0] - A[0]) - (B[0] - A[0]) * (C[1] - A[1])
            if abs(ny) < 1e-9:
                continue
            tri = (A, B, C) if ny > 0 else (A, C, B)
            if top:
                self.poly([(p[0], y1, p[1]) for p in tri], top)
            if bot:
                self.poly([(p[0], y0, p[1]) for p in reversed(tri)], bot)
        if not side:
            return
        outer_r = rings[0]
        hole_rs = rings[1:]

        def inside(x, z):
            return point_in_poly(x, z, outer_r) and not any(point_in_poly(x, z, h) for h in hole_rs)

        for r in rings:
            for i in range(len(r)):
                p, q = r[i], r[(i + 1) % len(r)]
                dx, dz = q[0] - p[0], q[1] - p[1]
                ln = math.hypot(dx, dz)
                if ln < 1e-6:
                    continue
                nx, nz = dz / ln, -dx / ln
                mx, mz = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
                if inside(mx + nx * 0.01, mz + nz * 0.01):
                    nx, nz = -nx, -nz
                quad = [(p[0], y0, p[1]), (q[0], y0, q[1]), (q[0], y1, q[1]), (p[0], y1, p[1])]
                # orient so the face normal points along (nx, nz)
                e1 = (dx, 0, dz)
                e2 = (0, y1 - y0, 0)
                cx, cz = e1[1] * e2[2] - e1[2] * e2[1], e1[0] * e2[1] - e1[1] * e2[0]
                if cx * nx + cz * nz < 0:
                    quad = quad[::-1]
                self.poly(quad, side)

    def finish(self, smooth=False, uv_scale=1.0):
        if not self.faces:
            return None
        me = bpy.data.meshes.new(self.name)
        me.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.fmat)
        box_uv(me, uv_scale)
        me.validate()
        ob = bpy.data.objects.new(self.name, me)
        self.coll.objects.link(ob)
        if smooth:
            for p in me.polygons:
                p.use_smooth = True
        return ob


def inset_rings(outer, holes, d):
    """the polygon (outer ring + holes) shrunk by d feet (mitred), as a list of (outer, holes)"""
    from shapely.geometry import Polygon
    poly = Polygon(clean_ring(outer), [clean_ring(h) for h in (holes or []) if len(clean_ring(h)) >= 3]).buffer(0)
    out = poly.buffer(-d, join_style=2, mitre_limit=10.0)
    geoms = getattr(out, "geoms", [out])
    return [(list(g.exterior.coords)[:-1], [list(i.coords)[:-1] for i in g.interiors]) for g in geoms if not g.is_empty]


def ring_band(outer, d_out, d_in):
    """the band between the ring grown by d_out and shrunk by d_in (feet): for parapets and copings"""
    from shapely.geometry import Polygon
    poly = Polygon(clean_ring(outer)).buffer(0)
    band = poly.buffer(d_out, join_style=2, mitre_limit=10.0).difference(poly.buffer(-d_in, join_style=2, mitre_limit=10.0))
    geoms = getattr(band, "geoms", [band])
    return [(list(g.exterior.coords)[:-1], [list(i.coords)[:-1] for i in g.interiors]) for g in geoms if not g.is_empty]


def clean_ring(r):
    out = []
    for p in r:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 0.004:
            out.append((p[0], p[1]))
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < 0.004:
        out.pop()
    return out


def box_uv(me, scale=1.0):
    """UVs in metres, projected along each face's dominant axis (like the app's world-space UVs)."""
    uv = me.uv_layers.new(name="UVMap")
    co = [v.co for v in me.vertices]
    data = uv.data
    for p in me.polygons:
        n = p.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            c = co[me.loops[li].vertex_index]
            if ax == 0:
                u, v = (c.y if n.x > 0 else -c.y), c.z
            elif ax == 1:
                u, v = (-c.x if n.y > 0 else c.x), c.z
            else:
                u, v = c.x, (c.y if n.z > 0 else -c.y)
            data[li].uv = (u * scale, v * scale)


def point_in_poly(x, z, poly):
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, zi = poly[i][0], poly[i][1]
        xj, zj = poly[j][0], poly[j][1]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            inside = not inside
        j = i
    return inside


def in_rect(x, z, r, pad=0.0):
    return r[0] - pad <= x <= r[2] + pad and r[1] - pad <= z <= r[3] + pad


# ====================================================================================================== objects
def coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def link(ob, c):
    c.objects.link(ob)
    return ob


def mesh_obj(name, bm, mats, c, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    c.objects.link(ob)
    return ob


def rbox(name, size, loc, mat, c, bevel=0.01, segs=3, rot=(0, 0, 0), sub=0, smooth=True, uv=1.0, wn=True):
    """a bevelled box (metres, centred at loc), soft if sub > 0"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    ob = mesh_obj(name, bm, [mat], c, smooth=smooth)
    box_uv(ob.data, uv)
    ob.location = loc
    ob.rotation_euler = rot
    if bevel > 0:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = segs
        md.limit_method = "NONE"
    if sub:
        md = ob.modifiers.new("soft", "SUBSURF")
        md.levels = sub
        md.render_levels = sub
    elif wn and smooth:
        md = ob.modifiers.new("wn", "WEIGHTED_NORMAL")
        md.keep_sharp = True
    return ob


def cyl(name, r, h, loc, mat, c, verts=48, bevel=0.0, r2=None, rot=(0, 0, 0), smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r if r2 is None else r2, depth=h)
    ob = mesh_obj(name, bm, [mat], c, smooth=smooth)
    box_uv(ob.data)
    ob.location = loc
    ob.rotation_euler = rot
    if bevel:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = 3
        md.limit_method = "ANGLE"
        md.angle_limit = math.radians(40)
    if smooth:
        md = ob.modifiers.new("wn", "WEIGHTED_NORMAL")
        md.keep_sharp = True
    return ob


def sphere(name, r, loc, mat, c, scale=(1, 1, 1), seg=32):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    ob = mesh_obj(name, bm, [mat], c, smooth=True)
    box_uv(ob.data)
    ob.location = loc
    ob.scale = scale
    return ob


def pillow(name, w, h, t, loc, rot, mat, c):
    """a soft square cushion: w x h, t thick, pinched at the seams"""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=14, y_segments=14, size=0.5)
    # make a closed pillow: front and back sheets joined at the rim
    verts = list(bm.verts)
    ret = bmesh.ops.duplicate(bm, geom=list(bm.faces) + list(bm.edges) + verts)
    back = [e for e in ret["geom"] if isinstance(e, bmesh.types.BMVert)]
    for v in verts:
        u, s = v.co.x * 2, v.co.y * 2
        puff = (1 - u * u) ** 0.7 * (1 - s * s) ** 0.7
        v.co = Vector((u * w / 2 * (1 - 0.06 * s * s), s * h / 2 * (1 - 0.06 * u * u), t / 2 * puff + 0.004))
    for v in back:
        u, s = v.co.x * 2, v.co.y * 2
        puff = (1 - u * u) ** 0.7 * (1 - s * s) ** 0.7
        v.co = Vector((u * w / 2 * (1 - 0.06 * s * s), s * h / 2 * (1 - 0.06 * u * u), -t / 2 * puff - 0.004))
    bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if all(v in set(back) for v in f.verts)])
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0)
    ob = mesh_obj(name, bm, [mat], c, smooth=True)
    box_uv(ob.data, 1.0)
    md = ob.modifiers.new("soft", "SUBSURF")
    md.levels = 1
    md.render_levels = 2
    ob.location = loc
    ob.rotation_euler = rot
    return ob


def emissive_strip(name, a, b, width, mat, c, normal=(0, 0, 1)):
    """a thin emissive quad from a to b (Blender coords), facing `normal`"""
    a, b, n = Vector(a), Vector(b), Vector(normal).normalized()
    d = (b - a).normalized()
    s = d.cross(n).normalized() * width / 2
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in (a - s, b - s, b + s, a + s)]
    f = bm.faces.new(vs)
    f.normal_update()
    if f.normal.dot(n) < 0:
        f.normal_flip()
    return mesh_obj(name, bm, [mat], c)


# ====================================================================================================== assets
class Assets:
    """glTF models imported once each, every mesh (variant) in its own hidden collection, placed as instances."""

    def __init__(self, dirs, root_coll):
        self.dirs = [Path(d) for d in dirs if d]
        self.root = root_coll
        self.variants = {}

    def find(self, name):
        for d in self.dirs:
            for p in (d / name / f"{name}_1k.gltf", d / "models" / name / f"{name}_1k.gltf"):
                if p.exists():
                    return p
        return None

    def load(self, name):
        if name in self.variants:
            return self.variants[name]
        path = self.find(name)
        if not path:
            print("  (missing asset)", name)
            self.variants[name] = {}
            return {}
        tmp = bpy.data.collections.new("tmp_" + name)
        bpy.context.scene.collection.children.link(tmp)
        vl = bpy.context.view_layer
        vl.active_layer_collection = vl.layer_collection.children[tmp.name]
        bpy.ops.import_scene.gltf(filepath=str(path))
        vl.update()
        out = {}
        meshes = [o for o in tmp.all_objects if o.type == "MESH"]
        for o in meshes:
            mw = o.matrix_world.copy()
            for p in list(o.users_collection):
                p.objects.unlink(o)
            o.parent = None
            o.matrix_world = mw
            vc = bpy.data.collections.new(f"asset:{name}:{o.name}")
            self.root.children.link(vc)
            vc.objects.link(o)
            bb = [mw @ Vector(cn) for cn in o.bound_box]
            vc.instance_offset = Vector(((min(v.x for v in bb) + max(v.x for v in bb)) / 2,
                                         (min(v.y for v in bb) + max(v.y for v in bb)) / 2, min(v.z for v in bb)))
            vc["size"] = [max(v[i] for v in bb) - min(v[i] for v in bb) for i in range(3)]
            out[o.name] = vc
        for o in list(tmp.all_objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(tmp)
        # one asset collection holding all variants of this model, for whole-model instances
        self.variants[name] = out
        return out

    def place(self, name, loc, rot=0.0, scale=1.0, c=None, variant=None, height=None):
        """an instance of one variant (default: the first / largest), bottom-centre at loc (Blender metres)"""
        vs = self.load(name)
        if not vs:
            return None
        if variant is None:
            key = max(vs, key=lambda k: vs[k]["size"][2])
        else:
            key = next((k for k in vs if k.endswith(variant)), None) or next(iter(vs))
        vc = vs[key]
        if height:
            scale = height / vc["size"][2]
        e = bpy.data.objects.new(f"{name}", None)
        e.instance_type = "COLLECTION"
        e.instance_collection = vc
        e.location = loc
        e.rotation_euler = (0, 0, rot)
        e.scale = (scale, scale, scale)
        (c or bpy.context.scene.collection).objects.link(e)
        return e


# ====================================================================================================== the structure
OUTDOOR = {"Sit-out", "Utility", "Parking", "Pool corridor", "Pool deck", "Swimming pool", "Pebble court", "Porch",
           "Front yard", "Balcony", "Bedroom 3 sit-out"}
GF_ROOM_LEVEL = {"Front yard": 0.05, "Parking": 0.25, "Utility": 1.0, "Pebble court": 1.0, "Swimming pool": 1.2}
FINISH = {"wood": "wood", "marble": "marble", "granite": "granite", "bath": "bath", "kitchen": "kitchen",
          "stone_out": "stoneOut", "pavers": "pavers", "lawn": "lawn", "pebble": "pebble", "concrete": "concrete",
          "garden": "soil", "pool": "poolTile", "rubber": "rubber"}


def build_structure(plan, M, C):
    L = plan["levels"]
    fl = plan["floors"]
    level = {"gf": L["gf"], "ff": L["ff"]}
    top = {"gf": L["ff"], "ff": L["roof"]}
    B = {k: MB(f"structure_{k}", C) for k in ("gf", "ff", "roof")}
    G = {k: MB(f"glass_{k}", C) for k in ("gf", "ff", "roof")}       # glass on its own object (no shadow casting issue)

    def void_indoor(k, x, z):
        return any(in_rect(x, z, v["r"]) and any(w in v["name"].lower() for w in ("living", "foyer", "stair"))
                   for v in fl[k]["voids"])

    def is_outside(k, x, z):
        if x < 0 or x > 64 or z < 0 or z > 40:
            return True
        if void_indoor(k, x, z):
            return False
        if any(in_rect(x, z, v["r"]) for v in fl[k]["voids"]):
            return True
        room = next((r for r in fl[k]["rooms"] if point_in_poly(x, z, r["poly"])), None)
        if not room:
            return (not any(in_rect(x, z, w, 0.02) for w in fl[k]["walls"]) and
                    not any(f.get("r") and in_rect(x, z, f["r"]) for f in fl[k]["fixtures"]) and
                    not (k == "ff" and 52 < x < 61.75 and z < 18.75))
        return room["name"] in OUTDOOR

    def is_bath(k, x, z):
        return any("toilet" in r["name"].lower() and point_in_poly(x, z, r["poly"]) for r in fl[k]["rooms"])

    def facade(k, d, r):
        x1, z1, x2, z2 = r
        front = d == "+z" and z2 > 35
        if k == "gf" and front and x2 <= 25.6:
            return M.stone
        if k == "gf" and d == "-x" and x1 >= 14.5 and x2 <= 15.5:
            return M.stone
        if k == "ff" and front and x1 >= 4 and x2 <= 25.6:
            return M.teakBoards
        if k == "ff" and d == "+x" and x1 >= 61.5:
            return M.paintWarm
        if k == "gf" and d == "-z" and z1 < 2.1:
            return M.paintWarm
        if k == "ff" and d == "+z" and z1 > 30.5 and z2 < 31.6 and x1 >= 42.4:
            return M.stone
        return M.paint

    def wall_mats(k, r):
        x1, z1, x2, z2 = r
        probe = {"+x": (x2 + 0.15, (z1 + z2) / 2), "-x": (x1 - 0.15, (z1 + z2) / 2),
                 "+z": ((x1 + x2) / 2, z2 + 0.15), "-z": ((x1 + x2) / 2, z1 - 0.15)}

        def side(d):
            px, pz = probe[d]
            if is_outside(k, px, pz):
                return facade(k, d, r)
            if is_bath(k, px, pz):
                return M.bathWall
            return M.plaster

        return [side("+x"), side("-x"), M.coping, M.ceiling, side("+z"), side("-z")]

    def same_band(w, r):
        if w["axis"] == "x":
            return abs(w["band"][0] - r[1]) < 0.02 and abs(w["band"][1] - r[3]) < 0.02
        return abs(w["band"][0] - r[0]) < 0.02 and abs(w["band"][1] - r[2]) < 0.02

    for k in ("gf", "ff"):
        f = fl[k]
        y0, y1 = level[k], top[k]
        b, g = B[k], G[k]
        for r in f["walls"]:
            wins = [w for w in f["windows"] if same_band(w, r) and
                    w["a"] < (r[2] if w["axis"] == "x" else r[3]) and w["b"] > (r[0] if w["axis"] == "x" else r[1])]
            mats = wall_mats(k, r)
            if not wins:
                b.box(r[0], y0, r[1], r[2], y1, r[3], mats)
                continue
            ax = wins[0]["axis"]
            lo, hi = (r[0], r[2]) if ax == "x" else (r[1], r[3])
            cuts = sorted([(max(lo, w["a"]), min(hi, w["b"]), w) for w in wins], key=lambda t: t[0])
            cur = lo

            def seg(a, bb_, ya, yb):
                if bb_ - a < 1e-3 or yb - ya < 1e-3:
                    return
                rr = [a, r[1], bb_, r[3]] if ax == "x" else [r[0], a, r[2], bb_]
                b.box(rr[0], ya, rr[1], rr[2], yb, rr[3], mats)

            for a, bb_, w in cuts:
                seg(cur, a, y0, y1)
                seg(a, bb_, y0, y0 + w["sill"])
                seg(a, bb_, y0 + w["head"], y1)
                window_unit(b, g, w, a, bb_, y0 + w["sill"], y0 + w["head"], M)
                cur = bb_
            seg(cur, hi, y0, y1)
        for w in f["low_walls"]:
            base = 0 if k == "gf" else level[k]
            h = L["gf"] + w["h"] if w["name"] == "Porch side wall" else w["h"]
            b.box(w["r"][0], base, w["r"][1], w["r"][2], base + h, w["r"][3],
                  [M.stone, M.stone, M.coping, M.stone, M.stone, M.stone])
        for o in f["openings"]:
            head = y0 + (plan["passage_head"] if o["kind"] == "passage" else plan["door_head"])
            c1, c2 = o["band"]
            rr = [o["a"], c1, o["b"], c2] if o["axis"] == "x" else [c1, o["a"], c2, o["b"]]
            b.box(rr[0], head, rr[1], rr[2], y1, rr[3], wall_mats(k, rr))
            if o["kind"] in ("door", "main"):
                door_unit(b, o, y0, head, M, o["kind"] == "main")
            if o["kind"] in ("glass", "glass_side"):
                sliding_door(b, g, o, y0, head, M)
        for gw in f["glass"]:
            glass_wall(b, g, gw, y0, top[k], M, plan["door_head"])

    # teak fins in front of the two-storey living glass
    for i in range(9):
        x = 27.6 + i * (12.8 / 8)
        B["ff"].box(x - 0.13, L["gf"] + 0.2, 36.55, x + 0.13, L["roof"] + 0.5, 37.55, M.teakClad)

    # plinth + ground-floor room floors
    for ring in plan["slabs"]["gf"]:
        B["gf"].slab(ring["outer"], ring["holes"], 0, L["gf"] - 0.02, (M.concrete, M.concrete, M.plinth))
    for r in fl["gf"]["rooms"]:
        y = GF_ROOM_LEVEL.get(r["name"], L["gf"])
        mat = getattr(M, FINISH.get(r["finish"], "concrete"))
        if r["name"] == "Swimming pool":
            continue
        base = 0 if (r["name"] in OUTDOOR or y < L["gf"]) else L["gf"] - 0.02
        B["gf"].slab(r["poly"], r["holes"], base, y, (mat, mat, M.plinth if y > 0.3 else mat))
    # first-floor slab with the voids, finishes; roof slab + parapet
    # slabs are shrunk by 3 mm so their edges never share a plane with the walls they rest on
    for ring in plan["slabs"]["ff"]:
        for o, h in inset_rings(ring["outer"], ring["holes"], 0.01):
            B["ff"].slab(o, h, L["ff"] - plan["slab"], L["ff"] - 0.02, (M.concrete, M.ceiling, M.paint))
    for r in fl["ff"]["rooms"]:
        mat = getattr(M, FINISH.get(r["finish"], "marble"))
        for o, h in inset_rings(r["poly"], r["holes"], 0.005):
            B["ff"].slab(o, h, L["ff"] - 0.02, L["ff"], (mat, M.ceiling, M.paint))
    for ring in plan["slabs"]["roof"]:
        for o, h in inset_rings(ring["outer"], ring["holes"], 0.01):
            B["roof"].slab(o, h, L["roof"] - plan["slab"], L["roof"], (M.roofTile, M.ceiling, M.paint))
        parapet(B["roof"], ring["outer"], L["roof"], L["roof"] + plan["parapet"], M)

    stair(B["gf"], plan, L["gf"], M)
    stair(B["ff"], plan, L["ff"], M)
    stair_room(B["roof"], plan, M)
    for r in fl["ff"]["railings"]:
        railing(B["ff"], G["ff"], r, level["ff"], M)

    objs = [m.finish() for m in list(B.values()) + list(G.values())]
    for o in objs:
        if o and o.name.startswith("glass"):
            o.visible_shadow = True
    return objs


def window_unit(b, g, w, a, bb_, ys, yh, M):
    c1, c2 = w["band"]
    mid, t, fw = (c1 + c2) / 2, 0.12, 0.17

    def rect(u1, y1, u2, y2, d1, d2, mat, into=b):
        if w["axis"] == "x":
            into.box(u1, y1, d1, u2, y2, d2, mat)
        else:
            into.box(d1, y1, u1, d2, y2, u2, mat)

    rect(a, ys, bb_, ys + fw, mid - t, mid + t, M.frame)
    rect(a, yh - fw, bb_, yh, mid - t, mid + t, M.frame)
    rect(a, ys + fw, a + fw, yh - fw, mid - t, mid + t, M.frame)
    rect(bb_ - fw, ys + fw, bb_, yh - fw, mid - t, mid + t, M.frame)
    n = max(1, round((bb_ - a) / 3))
    for i in range(1, n):
        u = a + (bb_ - a) * i / n
        rect(u - fw / 2, ys + fw, u + fw / 2, yh - fw, mid - t * 0.9, mid + t * 0.9, M.frame)
    rect(a + fw, ys + fw, bb_ - fw, yh - fw, mid - 0.02, mid + 0.02, M.glass, into=g)
    if ys > 0.5 + 1.5 or w["sill"] > 0.1:
        rect(a - 0.1, ys - 0.08, bb_ + 0.1, ys, c1 - 0.12, c2 + 0.12, M.granite)


def door_unit(b, o, y0, head, M, main):
    c1, c2 = o["band"]
    mid, w = (c1 + c2) / 2, o["b"] - o["a"]
    frame, lt = 0.25, 0.13

    def rect(u1, y1, u2, y2, d1, d2, mat, xf=None):
        if o["axis"] == "x":
            b.box(u1, y1, d1, u2, y2, d2, mat, xf)
        else:
            b.box(d1, y1, u1, d2, y2, u2, mat, xf)

    rect(o["a"], y0, o["a"] + frame, head - frame, c1 - 0.02, c2 + 0.02, M.teak)
    rect(o["b"] - frame, y0, o["b"], head - frame, c1 - 0.02, c2 + 0.02, M.teak)
    rect(o["a"], head - frame, o["b"], head, c1 - 0.02, c2 + 0.02, M.teak)
    leaves = 2 if main else 1
    lw = (w - 2 * frame) / leaves
    for i in range(leaves):
        hinge = o["a"] + frame if i == 0 else o["b"] - frame
        d = 1 if i == 0 else -1
        ang = (0.25 if main else 0.6) * d * (-1 if o["axis"] == "x" else 1)
        hx, hz = (hinge, mid) if o["axis"] == "x" else (mid, hinge)
        ca, sa = math.cos(ang), math.sin(ang)

        def xf(p, hx=hx, hz=hz, ca=ca, sa=sa):
            # three.js rotation.y: x' = x cos + z sin, z' = -x sin + z cos (local coords around the hinge)
            x, y, z = p
            return (hx + x * ca + z * sa, y, hz - x * sa + z * ca)

        hh = head - frame - y0
        if o["axis"] == "x":
            x1, x2 = sorted((0, lw * d))
            b.box(x1, y0, -lt / 2, x2, y0 + hh, lt / 2, M.teak, xf)
        else:
            z1, z2 = sorted((0, lw * d))
            b.box(-lt / 2, y0, z1, lt / 2, y0 + hh, z2, M.teak, xf)


def sliding_door(b, g, o, y0, head, M):
    c1, c2 = o["band"]
    mid, w = (c1 + c2) / 2, o["b"] - o["a"]

    def rect(u1, y1, u2, y2, d1, d2, mat, into=b):
        if o["axis"] == "x":
            into.box(u1, y1, d1, u2, y2, d2, mat)
        else:
            into.box(d1, y1, u1, d2, y2, u2, mat)

    fw = 0.15
    for u1, u2, off in ((o["a"], o["a"] + w * 0.55, -0.07), (o["a"] + w * 0.45, o["b"], 0.07)):
        rect(u1, y0, u2, y0 + fw, mid + off - 0.05, mid + off + 0.05, M.frame)
        rect(u1, head - fw, u2, head, mid + off - 0.05, mid + off + 0.05, M.frame)
        rect(u1, y0 + fw, u1 + fw, head - fw, mid + off - 0.05, mid + off + 0.05, M.frame)
        rect(u2 - fw, y0 + fw, u2, head - fw, mid + off - 0.05, mid + off + 0.05, M.frame)
        rect(u1 + fw, y0 + fw, u2 - fw, head - fw, mid + off - 0.015, mid + off + 0.015, M.glass, into=g)


def glass_wall(b, g, gw, y0, y1, M, door_head):
    x1, z1, x2, z2 = gw["line"]
    along_x = abs(z1 - z2) < 1e-6
    a, bb_ = (min(x1, x2), max(x1, x2)) if along_x else (min(z1, z2), max(z1, z2))
    c = z1 if along_x else x1

    def rect(u1, ya, u2, yb, d1, d2, mat, into=b):
        if along_x:
            into.box(u1, ya, d1, u2, yb, d2, mat)
        else:
            into.box(d1, ya, u1, d2, yb, u2, mat)

    head = y0 + door_head if gw["kind"] == "slider" else y1
    if gw["kind"] == "slider":
        rect(a, head, bb_, y1, c - 0.19, c + 0.19, M.paint)
    n = max(2, round((bb_ - a) / 3.5))
    for i in range(n + 1):
        u = a + (bb_ - a) * i / n
        rect(u - 0.08, y0 + 0.15, u + 0.08, head - 0.15, c - 0.1, c + 0.1, M.frame)
    rect(a, y0, bb_, y0 + 0.15, c - 0.1, c + 0.1, M.frame)
    rect(a, head - 0.15, bb_, head, c - 0.1, c + 0.1, M.frame)
    rect(a, y0 + 0.15, bb_, head - 0.15, c - 0.02, c + 0.02, M.glass, into=g)


def railing(b, g, r, y0, M):
    x1, z1, x2, z2 = r
    along_x = abs(z1 - z2) < 1e-6
    a, bb_ = (min(x1, x2), max(x1, x2)) if along_x else (min(z1, z2), max(z1, z2))
    c = z1 if along_x else x1

    def rect(u1, ya, u2, yb, d1, d2, mat, into=b):
        if along_x:
            into.box(u1, ya, d1, u2, yb, d2, mat)
        else:
            into.box(d1, ya, u1, d2, yb, u2, mat)

    h = 3.5
    rect(a, y0 + h - 0.12, bb_, y0 + h, c - 0.09, c + 0.09, M.steel)
    n = max(1, round((bb_ - a) / 4))
    for i in range(n + 1):
        u = a + (bb_ - a) * i / n
        rect(u - 0.06, y0, u + 0.06, y0 + h - 0.12, c - 0.06, c + 0.06, M.steel)
    rect(a, y0 + 0.15, bb_, y0 + h - 0.12, c - 0.02, c + 0.02, M.glass, into=g)


def parapet(b, ring, y0, y1, M):
    """a 4.5 in parapet just inside the roof's edge, with a coping that overhangs both sides by an inch: built as
    one band polygon each, so corners never overlap"""
    t = 0.375
    for o, h in ring_band(ring, -0.01, t):
        b.slab(o, h, y0, y1, (None, None, M.paint))
    for o, h in ring_band(ring, 0.07, t + 0.08):
        b.slab(o, h, y1, y1 + 0.15, (M.coping, M.coping, M.coping))


def stair_heights(plan):
    s = plan["stair"]
    n = s["risers"][0] + s["risers"][1]
    return plan["floor_to_floor"] / n, n


def stair(b, plan, y0, M):
    s = plan["stair"]
    riser, _ = stair_heights(plan)
    n1, n2 = s["risers"]
    t = s["tread"]
    side = [M.paint, M.paint, M.granite, M.ceiling, M.granite, M.paint]
    for k in range(n1 - 1):
        zf = s["first_nosing_z"] - k * t
        zb = s["landing"][3] if k == n1 - 2 else zf - t
        b.box(s["x_up"][0], y0, zb, s["x_up"][1], y0 + (k + 1) * riser, zf, side)
    yl = y0 + n1 * riser
    b.box(s["landing"][0], yl - 0.5, s["landing"][1], s["landing"][2], yl, s["landing"][3],
          [M.paint, M.paint, M.granite, M.ceiling, M.paint, M.paint])
    for k in range(n2 - 1):
        zb = s["landing"][3] + k * t + (s["down_last_nosing_z"] - s["landing"][3] - (n2 - 2) * t)
        zf = zb + t
        zs = s["landing"][3] if k == 0 else zb
        b.box(s["x_down"][0], yl + k * riser, zs, s["x_down"][1], yl + (k + 1) * riser, zf, side)
    for x in (s["well"][0], s["well"][1]):
        up = x == s["well"][0]
        za, zb = (s["first_nosing_z"], s["landing"][3]) if up else (s["landing"][3], s["down_last_nosing_z"] + t)
        ya, yb = (y0 + riser, yl) if up else (yl, y0 + plan["floor_to_floor"])
        posts = 6
        for i in range(posts + 1):
            f = i / posts
            z, y = za + (zb - za) * f, ya + (yb - ya) * f
            b.box(x - 0.035, y, z - 0.035, x + 0.035, y + 3, z + 0.035, M.steel)
        # the handrail: one bar along the slope, 3 ft above the nosings (a level box, sheared in height)
        slope = (yb - ya) / (zb - za)
        b.box(x - 0.05, -0.05, min(za, zb), x + 0.05, 0.05, max(za, zb), M.steel,
              xf=lambda p, za=za, ya=ya, slope=slope: (p[0], ya + 3 + p[1] + (p[2] - za) * slope, p[2]))


def stair_room(b, plan, M):
    x1, z1, x2, z2 = plan["stair_room"]
    y0 = plan["levels"]["roof"]
    y1 = y0 + 9
    t = 0.375
    S = [M.stone, M.stone, M.coping, M.ceiling, M.stone, M.stone]
    b.box(x1, y0, z1, x1 + t, y1, z2, S)
    b.box(x2 - t, y0, z1, x2, y1, z2, S)
    b.box(x1, y0, z1, x2, y1, z1 + t, S)
    b.box(x1, y0, z2 - t, 29.5, y1, z2, S)
    b.box(33.0, y0, z2 - t, x2, y1, z2, S)
    b.box(29.5, y0 + 8, z2 - t, 33.0, y1, z2, S)
    b.box(x1 - 0.3, y1, z1 - 0.3, x2 + 0.3, y1 + 0.6, z2 + 0.3, [M.paint, M.paint, M.concrete, M.ceiling, M.paint, M.paint])
    b.box(25.5, y0 - plan["slab"], 16.42, 34.0, y0, z2 - t, [M.paint, M.paint, M.granite, M.ceiling, M.paint, M.paint])


# ====================================================================================================== fixtures
def build_fixtures(plan, M, C, A):
    L = plan["levels"]
    b = MB("fixtures", C)
    for k in ("gf", "ff"):
        y0 = L[k]
        for f in plan["floors"][k]["fixtures"]:
            kind = f["kind"]
            if kind == "closet":
                x1, z1, x2, z2 = f["r"]
                b.box(x1, y0, z1, x2, y0 + 8, z2, M.teak)
                n = max(2, round((z2 - z1) / 1.7))
                for i in range(1, n):
                    z = z1 + (z2 - z1) * i / n
                    b.box(x1 - 0.01, y0 + 0.3, z - 0.02, x2 + 0.01, y0 + 7.7, z + 0.02, M.black)
            elif kind == "seats":
                for t in f["tiers"]:
                    for p in t["parts"]:
                        b.box(p[0], y0, p[1], p[2], y0 + t["h"], p[3],
                              [M.woodWarm, M.woodWarm, M.woodWarm, M.ceiling, M.woodWarm, M.woodWarm])
            elif kind == "pool":
                pool(b, f["r"], M, C)
            elif kind == "steps":
                x1, z1, x2, z2 = f["r"]
                n = f["n"]
                d, h = (z2 - z1) / n, L["gf"] / (n + 1)
                for i in range(n):
                    b.box(x1, 0, z1 + i * d, x2, L["gf"] - (i + 1) * h, z2, M.granite)
            elif kind == "court":
                x1, z1, x2, z2 = f["r"]
                for i in range(4):
                    b.box(x1 + 1.2 + i * 2.2, 1.0, z1 + 2.0, x1 + 2.6 + i * 2.2, 1.12, z1 + 3.2, M.granite)
                A.place("pachira_aquatica_01", V(x2 - 1.8, 1.0, z2 - 1.8), 0.4, c=C, height=7 * FT, variant="leaves_d")
            elif kind == "garden":
                x1, z1, x2, z2 = f["r"]
                b.box(x1 + 0.2, y0, z1 + 0.2, x2 - 0.2, y0 + 0.6, z2 - 0.2,
                      [M.stone, M.stone, M.soil, M.stone, M.stone, M.stone])
                yy = y0 + 0.6
                A.place("pachira_aquatica_01", V(x1 + 2.0, yy, z1 + 2.6), 0.3, c=C, height=8.5 * FT, variant="leaves_d")
                A.place("pachira_aquatica_01", V(x1 + 6.0, yy, z1 + 1.6), 1.9, c=C, height=6.0 * FT, variant="leaves_c")
                for i, (fx, fz) in enumerate(((0.2, 0.75), (0.5, 0.45), (0.8, 0.7), (0.65, 0.2), (0.35, 0.2))):
                    A.place("fern_02", V(x1 + (x2 - x1) * fx, yy, z1 + (z2 - z1) * fz), i * 1.3, c=C, scale=1.3,
                            variant="bc"[i % 2])
                A.place("calathea_orbifolia_01", V(x1 + 4.2, yy, z1 + 3.8), 0.5, c=C, scale=1.6)
            elif kind == "planter":
                x1, z1, x2, z2 = f["r"]
                S = [M.teakBoards, M.teakBoards, M.soil, M.ceiling, M.teakBoards, M.teakBoards]
                b.box(x1, y0 - 0.5, z1, x2, y0 + 2.0, z2, S)
                planter_flowers(A, C, x1, z1, x2, z2, y0 + 2.0)
    return b.finish()


def planter_flowers(A, C, x1, z1, x2, z2, y):
    import random
    rnd = random.Random(7)
    x = x1 + 0.5
    while x < x2 - 0.4:
        for zz in (z1 + 0.9, (z1 + z2) / 2 + 0.2, z2 - 0.8):
            name = rnd.choice(["periwinkle_plant", "periwinkle_plant", "shrub_sorrel_01"])
            var = rnd.choice(["01_LOD0", "02_LOD0", "03_LOD0"]) if name == "periwinkle_plant" else "_d"
            A.place(name, V(x + rnd.uniform(-0.3, 0.3), y, zz + rnd.uniform(-0.25, 0.25)), rnd.uniform(0, 6.28),
                    c=C, scale=rnd.uniform(1.6, 2.2) if name == "periwinkle_plant" else 5.0, variant=var)
        x += rnd.uniform(0.9, 1.3)
    # a trailing green edge
    x = x1 + 0.6
    while x < x2 - 0.5:
        A.place("shrub_04", V(x, y, z2 - 0.25), rnd.uniform(-0.4, 0.4) + R, c=C, scale=1.8)
        x += 1.6


def pool(b, r, M, C):
    x1, z1, x2, z2 = r
    top, water, bottom, t = 1.5, 1.2, -3.5, 0.4
    b.box(x1, bottom, z1, x2, bottom + 0.3, z2, M.poolTile)
    b.box(x1, bottom, z1, x1 + t, top, z2, M.poolTile)
    b.box(x2 - t, bottom, z1, x2, top, z2, M.poolTile)
    b.box(x1, bottom, z1, x2, top, z1 + t, M.poolTile)
    b.box(x1, bottom, z2 - t, x2, top, z2, M.poolTile)
    for bx in ((x1 - 0.2, z1, x2 + 0.2, z1 + t + 0.4), (x1 - 0.2, z2 - t - 0.4, x2 + 0.2, z2 + 0.2),
               (x1 - 0.2, z1, x1 + t + 0.4, z2), (x2 - t - 0.4, z1, x2 + 0.2, z2)):
        b.box(bx[0], top, bx[1], bx[2], top + 0.12, bx[3], M.granite)
    wb = MB("pool water", C)
    wb.box(x1 + t, bottom + 0.3, z1 + t, x2 - t, water, z2 - t, [None, None, M.water, None, None, None])
    wb.finish()
    b.box(x1, 0, z2, x2 + 3.0, top - 0.02, z2 + 1.0, [M.plinth, M.plinth, M.deck, M.plinth, M.plinth, M.plinth])


# ====================================================================================================== surroundings
def build_env(M, C, A, gate_open=True):
    b = MB("surroundings", C)
    for x1, z1, x2, z2 in ((-80, -60, 150, 2.75), (-80, 2.75, 52, 40), (60.5, 2.75, 150, 40), (52, 19.07, 60.5, 40)):
        b.box(x1, -0.3, z1, x2, -0.02, z2, M.lawn)
    b.box(-80, -0.3, 82, 150, -0.02, 160, M.lawn)
    b.box(-80, -0.25, 40, 150, 0.0, 75, M.asphalt)
    # footpath on both sides of the road
    b.box(-80, 0.0, 41.2, 150, 0.4, 46.0, M.stoneOut)
    b.box(-80, -0.25, 40, 150, 0.45, 41.2, M.concrete)
    b.box(-80, 0.0, 75, 150, 0.4, 82, M.stoneOut)
    for x in range(-76, 150, 12):
        b.box(x, 0.0, 57.3, x + 6, 0.02, 57.7, M.paint)
    W = [M.stone, M.stone, M.coping, M.stone, M.stone, M.stone]
    P = [M.paint, M.paint, M.coping, M.paint, M.paint, M.paint]
    b.box(0, 0, -0.5, 64, 5, 0, P)
    b.box(-0.5, 0, -0.5, 0, 5, 40.5, P)
    b.box(0, 0, 40, 44.0, 3.5, 40.5, W)
    b.box(48.5, 0, 40, 52.0, 3.5, 40.5, W)
    b.box(63.5, 0, 40, 64.0, 3.5, 40.5, W)
    for x in (43.4, 48.5, 51.5, 63.2):
        b.box(x, 0, 39.9, x + 0.8, 4.6, 40.6, W)
    # car gate: two teak-slat leaves on black frames, swung open into the parking
    leaves = [(52.3, 57.75, 1), (63.2, 57.75, -1)]
    for hinge, end, d in leaves:
        ang = (1.35 if gate_open else 0.0) * d
        ca, sa = math.cos(ang), math.sin(ang)

        def xf(p, hinge=hinge, ca=ca, sa=sa):
            x, y, z = p
            lx, lz = x - hinge, z - 40.25
            return (hinge + lx * ca - lz * sa, y, 40.25 + lx * sa + lz * ca)

        lo, hi = sorted((hinge, end))
        xx = lo + 0.15
        while xx < hi - 0.2:
            b.box(xx, 0.3, 40.15, xx + 0.3, 4.2, 40.35, M.teak, xf)
            xx += 0.55
        b.box(lo, 0.2, 40.1, hi, 0.45, 40.4, M.frame, xf)
        b.box(lo, 4.1, 40.1, hi, 4.35, 40.4, M.frame, xf)
    xx = 44.4
    while xx < 48.4:
        b.box(xx, 0.3, 40.15, xx + 0.28, 4.0, 40.35, M.teak)
        xx += 0.5
    return b.finish()


# ====================================================================================================== styling
def pbox(name, x1, y1, z1, x2, y2, z2, mat, C, **kw):
    """a bevelled box given in plan feet (x north, y up, z east)"""
    x1, x2 = sorted((x1, x2))
    y1, y2 = sorted((y1, y2))
    z1, z2 = sorted((z1, z2))
    return rbox(name, ((z2 - z1) * FT, (x2 - x1) * FT, (y2 - y1) * FT), V((x1 + x2) / 2, (y1 + y2) / 2, (z1 + z2) / 2),
                mat, C, **kw)


def pcyl(name, x, y0, z, r_ft, h_ft, mat, C, top_ft=None, **kw):
    """a vertical cylinder standing on plan (x, y0, z), radius (bottom) and height in feet; top_ft = top radius"""
    if top_ft is not None:
        kw["r2"] = top_ft * FT
    return cyl(name, r_ft * FT, h_ft * FT, V(x, y0 + h_ft / 2, z), mat, C, **kw)


def style_living(plan, M, C, A, lights):
    """The double-height living room, redesigned (owner: "modern, wood + stone"; reference brief 4.2): fluted teak
    TV wall, warm grey marble TV panel, honed stone floor, teak-slat walkway soffit with linear light, coves and spots,
    ledgestone on the upper side wall, a globe pendant cluster, sheers and drapes, an L-sofa with cushions and a throw,
    wool rug, round coffee tables with books and flowers, cognac lounge chair, black arc lamp, plants, art."""
    y = plan["levels"]["gf"]           # 1.5 ft
    ff = plan["levels"]["ff"]          # 12.5
    roofc = plan["levels"]["roof"] - plan["slab"]   # 23.0 (roof slab underside)
    ffc = ff - plan["slab"]            # 12.0 (first-floor slab underside)

    # ---- fluted teak wall, full height, on the living room's south wall (x = 25.5), z 24.45 .. 35.7: 25 mm flutes
    slats = MB("fluted teak wall", C)
    back = MB("fluted backing", C)
    back.box(25.5, y, 24.45, 25.55, roofc, 35.72, M.black)
    z, w, gap = 24.47, 0.082, 0.033
    while z + w < 35.72:
        slats.box(25.55, y, z, 25.61, roofc, z + w, M.teakClad)
        z += w + gap
    so = slats.finish()
    md = so.modifiers.new("bevel", "BEVEL")
    md.width = 0.003
    md.segments = 2
    md.limit_method = "ANGLE"
    back.finish()
    # a 3000 K linear light at the top of the flutes, grazing down so each flute casts a fine shadow
    lights.area("teak grazer", V(25.85, roofc - 0.15, 30.1), size=(11.0 * FT, 0.04), watts=25, kelvin=3000,
                aim=(0, -0.12, -1))
    emissive_strip("teak grazer line", V(25.85, roofc - 0.12, 24.6), V(25.85, roofc - 0.12, 35.6), 0.02, M.led, C,
                   normal=(0, 0, -1))

    # ---- warm grey marble TV panel (proud of the flutes), floating teak console with a glow under it, 65" TV
    zc = 30.6
    pbox("marble tv wall", 25.61, y, zc - 4.2, 25.78, y + 10.0, zc + 4.2, M.marbleWarm, C, bevel=0.004, segs=2, smooth=False)
    pbox("tv console", 25.78, y + 1.25, zc - 3.4, 27.2, y + 2.35, zc + 3.4, M.teak, C, bevel=0.006, segs=2, smooth=False)
    emissive_strip("console glow", V(26.5, y + 1.23, zc - 3.25), V(26.5, y + 1.23, zc + 3.25), 0.03, M.led, C,
                   normal=(0, 0, -1))
    tv_w, tv_h = 57 * 0.0254 / FT, 32 * 0.0254 / FT
    pbox("tv", 25.78, y + 4.9 - tv_h / 2, zc - tv_w / 2, 25.87, y + 4.9 + tv_h / 2, zc + tv_w / 2, M.screen, C, bevel=0.003,
         segs=1, smooth=False)
    top = y + 2.35
    A.place("ceramic_vase_01", V(26.5, top, zc + 2.85), 0, c=C, scale=1.0)
    A.place("ceramic_vase_04", V(26.4, top, zc + 2.3), 0.6, c=C, scale=0.8)
    books(C, M, V(26.5, top, zc - 2.7), 0.1, n=3)
    A.place("potted_plant_01", V(26.5, top, zc - 1.9), 0.3, c=C, scale=0.5)

    # ---- the band between the two storeys of glass, teak inside
    band = MB("glass band teak", C)
    band.box(27.5, y + 8.0, 35.62, 40.5, ff, 35.75, M.teakClad)
    band.finish()

    # ---- ledgestone on the upper side wall of the north void (x = 42.5, faces south), lit by a grazing line at the top
    stone = MB("ledgestone side wall", C)
    stone.box(42.38, ff, 24.4, 42.5, roofc, 30.75, M.stone)
    stone.box(42.38, ff, 31.5, 42.5, roofc, 35.72, M.stone)
    st = stone.finish()
    lights.area("stone grazer", V(42.2, roofc - 0.15, 30.0), size=(11.0 * FT, 0.04), watts=20, kelvin=3000, aim=(0, 0.12, -1))
    emissive_strip("stone grazer line", V(42.2, roofc - 0.12, 24.6), V(42.2, roofc - 0.12, 35.5), 0.02, M.led, C,
                   normal=(0, 0, -1))

    # ---- false ceiling with a cove in the low zone under the corridor, recessed 3000 K spots (7 W, 24 deg)
    fc = MB("false ceiling", C)
    drop = 0.7
    zone = (25.5, 19.125, 42.5, 24.375)
    inset = 0.35
    fy0, fy1 = ffc - drop, ffc - drop + 0.25
    fc.box(zone[0] + inset, fy0, zone[1] + inset, zone[2] - inset, fy1, zone[3] - inset, M.ceiling)
    fc.finish()
    e = inset + 0.06
    for (xa, za, xb, zb) in ((zone[0] + e, zone[1] + e, zone[2] - e, zone[1] + e), (zone[0] + e, zone[3] - e, zone[2] - e, zone[3] - e),
                             (zone[0] + e, zone[1] + e, zone[0] + e, zone[3] - e), (zone[2] - e, zone[1] + e, zone[2] - e, zone[3] - e)):
        emissive_strip("cove", V(xa, fy1 + 0.01, za), V(xb, fy1 + 0.01, zb), 0.025, M.led, C, normal=(0, 0, 1))
    lens = M.emit("spot lens", 3000, 60.0)
    for i, (sx, sz) in enumerate(((28.4, 21.75), (32.4, 21.75), (36.4, 21.75), (40.2, 21.75))):
        pcyl(f"spot trim {i}", sx, fy0 - 0.03, sz, 0.14, 0.03, M.black, C, verts=24)
        pcyl(f"spot lens {i}", sx, fy0 - 0.035, sz, 0.08, 0.01, lens, C, verts=24)
        lights.spot(f"spot {i}", V(sx, fy0 - 0.2, sz), (0, 0, -1), watts=60, kelvin=3000, angle=30, blend=0.5, radius=0.015)

    # ---- the walkway's underside: teak slats with a recessed linear light, a cove line along both edges
    wk = (31.5, 24.375, 36.75, 35.62)
    soff = MB("walkway soffit teak", C)
    sb = MB("walkway soffit backing", C)
    sy = ffc - 0.5
    sb.box(wk[0] + 0.3, sy + 0.12, wk[1], wk[2] - 0.3, ffc, wk[3], M.black)
    for xa in (wk[0] + 0.25, wk[2] - 0.3):      # side fascias
        soff.box(xa, sy, wk[1], xa + 0.05, ffc, wk[3], M.teak)
    x = wk[0] + 0.32
    mid = (wk[0] + wk[2]) / 2
    while x + 0.2 < wk[2] - 0.32:
        if abs(x + 0.1 - mid) > 0.18:
            soff.box(x, sy, wk[1] + 0.02, x + 0.2, sy + 0.12, wk[3], M.teak)
        x += 0.27
    so = soff.finish()
    md = so.modifiers.new("bevel", "BEVEL")
    md.width = 0.003
    md.segments = 1
    md.limit_method = "ANGLE"
    sb.finish()
    emissive_strip("walkway linear light", V(mid, sy + 0.1, wk[1] + 0.2), V(mid, sy + 0.1, wk[3] - 0.1), 0.06, M.led, C,
                   normal=(0, 0, -1))
    for xa in (wk[0] + 0.12, wk[2] - 0.12):
        emissive_strip("walkway cove", V(xa, ffc - 0.06, wk[1] + 0.1), V(xa, ffc - 0.06, wk[3] - 0.1), 0.03, M.led, C,
                       normal=(0, 0, -1))

    # ---- statement pendant: a cluster of opal globes on long drops in the north void, lowest about 3.5 m up
    for i, (gx, gz, drop_ft, d) in enumerate(((37.6, 32.2, 10.4, 1.15), (38.9, 33.4, 11.5, 0.95), (38.0, 34.4, 9.4, 0.85),
                                               (39.5, 32.0, 10.0, 0.75), (37.4, 35.0, 10.9, 1.0))):
        yb = roofc - drop_ft
        sphere(f"globe {i}", d * FT / 2, V(gx, yb, gz), M.opal, C)
        cyl(f"cable {i}", 0.0025, (roofc - yb - d / 2) * FT, V(gx, (yb + d / 2 + roofc) / 2, gz), M.black, C, verts=8,
            smooth=False)
        pcyl(f"cap {i}", gx, yb + d / 2 - 0.05, gz, 0.12, 0.16, M.brass, C, verts=24)
    pcyl("canopy", 38.3, roofc - 0.12, 33.4, 0.9, 0.12, M.brass, C)

    # ---- curtains on a ceiling track: sheers half drawn, taupe drapes stacked at the ends
    curtain(C, "sheer south", M.sheer, 27.6, 30.4, 35.42, y + 0.05, roofc - 0.15, amp=0.09, wave=0.42)
    curtain(C, "sheer north", M.sheer, 37.8, 40.4, 35.42, y + 0.05, roofc - 0.15, amp=0.09, wave=0.42)
    curtain(C, "drape south", M.drape, 25.75, 27.7, 35.2, y + 0.03, roofc - 0.15, amp=0.16, wave=0.6)
    curtain(C, "drape north", M.drape, 40.3, 42.3, 35.2, y + 0.03, roofc - 0.15, amp=0.16, wave=0.6)
    tr = MB("curtain tracks", C)
    tr.box(25.6, roofc - 0.12, 35.1, 31.4, roofc, 35.55, M.black)
    tr.box(36.85, roofc - 0.12, 35.1, 42.4, roofc, 35.55, M.black)
    tr.finish()

    # ---- wool rug (about 3.2 x 3.4 m), L-sofa, round coffee tables at two heights
    rug(C, M, 28.1, y, 23.9, 39.1, 34.4)
    sofa(C, M, y)
    soft("pouf", 30.0, y + 0.06, 32.2, 31.6, y + 1.35, 33.8, M.ivoryBoucle, C, r=0.12)
    pcyl("coffee table stone", 33.8, y + 0.08, 29.3, 1.05, 1.2, M.travertine, C, bevel=0.01)
    pcyl("coffee table teak", 31.9, y + 0.08, 30.6, 0.8, 0.95, M.teak, C, bevel=0.008)
    books(C, M, V(33.6, y + 1.28, 28.8), 0.4, n=3)
    A.place("ceramic_vase_02", V(34.1, y + 1.28, 29.7), 0, c=C, scale=0.9)
    flowers(C, M, V(34.1, y + 1.28, 29.7) + Vector((0, 0, 0.29)))
    A.place("ceramic_vase_04", V(31.9, y + 1.03, 30.6), 0.3, c=C, scale=0.7)

    # ---- cognac leather lounge chair facing the sofa, black arc floor lamp over it, stone side table
    A.place("mid_century_lounge_chair", V(29.8, y, 27.4), math.radians(205), c=C)
    arc_lamp(C, M, lights, base=(27.6, y, 25.2), head=(29.6, y + 6.4, 27.2))
    pcyl("side table", 28.0, y + 0.06, 30.0, 0.55, 1.55, M.travertine, C, bevel=0.006)
    pot(C, M, V(28.0, y + 1.61, 30.0), 0.09, 0.14, M.ceramicW)
    A.place("fern_02", V(28.0, y + 1.61 + 0.43, 30.0), 0.0, c=C, scale=0.45, variant="_b")

    # ---- plants: a tall pachira in a stone planter by the glass, a calathea by the TV wall
    pot(C, M, V(41.4, y, 34.5), 0.3, 0.55, M.potStone)
    A.place("pachira_aquatica_01", V(41.4, y + 1.7, 34.5), 0.8, c=C, height=1.6, variant="leaves_d")
    A.place("pachira_aquatica_01", V(41.4, y + 1.7, 34.5), 0.8, c=C, height=1.15, variant="bark_d")
    pot(C, M, V(26.5, y, 35.0), 0.2, 0.45, M.ceramicT)
    A.place("calathea_orbifolia_01", V(26.5, y + 1.42, 35.0), 0.2, c=C, scale=2.2, variant="_a")

    # ---- art: a large abstract canvas in warm neutrals on the north wall by the glass (x = 42.5, faces south)
    za, zb, ya, yb = 31.9, 35.2, y + 3.4, y + 8.2
    pbox("art frame", 42.38, ya, za, 42.5, yb, zb, M.black, C, bevel=0.003, segs=1, smooth=False)
    art = pbox("art", 42.35, ya + 0.1, za + 0.1, 42.38, yb - 0.1, zb - 0.1, M.canvasArt, C, bevel=0.0, smooth=False)
    uv_fit(art)


def arc_lamp(C, M, lights, base, head):
    """a black arc floor lamp: marble base, a thin arm bending over to a dome shade (plan feet)"""
    b, h = V(*base), V(*head)
    cyl("arc lamp base", 0.17, 0.04, b + Vector((0, 0, 0.02)), M.marbleWarm, C, bevel=0.005)
    pts = []
    up = b.z + (h.z - b.z) * 1.12
    for i in range(25):
        t = i / 24
        # quadratic bezier: base -> high control over the base -> head
        c = Vector((b.x, b.y, up))
        p = (1 - t) ** 2 * b + 2 * (1 - t) * t * c + t * t * (h + Vector((0, 0, 0.12)))
        pts.append(p)
    for i in range(len(pts) - 1):
        d = pts[i + 1] - pts[i]
        seg = cyl(f"arc {i}", 0.008, d.length + 0.004, (pts[i] + pts[i + 1]) / 2, M.black, C, verts=8, smooth=True)
        seg.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    shade = sphere("arc shade", 0.17, h + Vector((0, 0, 0.02)), M.black, C, scale=(1, 1, 0.55))
    me = shade.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.01], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    sol = shade.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.004
    sphere("arc bulb", 0.035, h - Vector((0, 0, 0.01)), M.emit("bulb", 2700, 40.0), C, seg=16)
    lights.spot("arc lamp", h - Vector((0, 0, 0.03)), (0, 0, -1), watts=40, kelvin=2700, angle=110, blend=0.8, radius=0.04)


def uv_fit(ob):
    """UVs 0..1 over the object's extent along Blender X (plan z) and Z (height): for the canvas"""
    me = ob.data
    co = [v.co for v in me.vertices]
    xs = [c.x for c in co]
    zs = [c.z for c in co]
    uv = me.uv_layers[0].data
    for p in me.polygons:
        for li in p.loop_indices:
            c = co[me.loops[li].vertex_index]
            uv[li].uv = ((c.x - min(xs)) / (max(xs) - min(xs)), (c.z - min(zs)) / (max(zs) - min(zs)))


def curtain(C, name, mat, xa, xb, zc, ya, yb, amp=0.1, wave=0.5):
    """a pleated curtain across plan x from xa to xb, hanging at plan z = zc"""
    n = max(8, int((xb - xa) / wave * 10))
    bm = bmesh.new()
    rows = []
    for j, yy in enumerate((ya, ya + 0.25, yb - 0.3, yb)):
        row = []
        for i in range(n + 1):
            x = xa + (xb - xa) * i / n
            zz = zc + amp * math.sin(2 * math.pi * (x - xa) / wave) * (1.15 if j == 0 else 1.0)
            row.append(bm.verts.new(V(x, yy, zz)))
        rows.append(row)
    for j in range(len(rows) - 1):
        for i in range(n):
            bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    ob = mesh_obj(name, bm, [mat], C, smooth=True)
    box_uv(ob.data)
    return ob


def soft(name, x1, y1, z1, x2, y2, z2, mat, C, r=0.06):
    """an upholstered block (plan feet): bevelled, then subdivided once for soft, slightly rounded faces"""
    return pbox(name, x1, y1, z1, x2, y2, z2, mat, C, bevel=r, segs=2, sub=2)


def rug(C, M, x1, y, z1, x2, z2, border=0.55):
    """a flat-woven wool rug: taupe field with a cream border, so it reads against a light floor (plan feet)"""
    pbox("rug border", x1, y, z1, x2, y + 0.05, z2, M.rugBorder, C, bevel=0.006, segs=2, smooth=False)
    pbox("rug field", x1 + border, y, z1 + border, x2 - border, y + 0.06, z2 - border, M.rugTaupe, C, bevel=0.004, segs=1,
         smooth=False)


def sofa(C, M, y):
    """an L-shaped sectional in sage velvet: the main run faces the TV wall (south) with its back to the foyer
    opening; a chaise at the glass end projects toward the TV. Plan feet."""
    s = M.sageVelvet
    xb, xf = 41.2, 38.0          # main run: back edge (north), front edge
    z0, z1 = 24.6, 33.4          # arm end, chaise end
    xc = 34.6                    # chaise front
    zc = 30.6                    # chaise inner side
    base_top = y + 0.95
    st, bt = base_top + 0.45, base_top + 1.35
    pbox("sofa plinth", xf + 0.15, y, z0 + 0.15, xb - 0.15, y + 0.4, z1 - 0.15, M.black, C, bevel=0.004, segs=1, smooth=False)
    pbox("chaise plinth", xc + 0.15, y, zc + 0.15, xf + 0.2, y + 0.4, z1 - 0.15, M.black, C, bevel=0.004, segs=1, smooth=False)
    soft("sofa base", xf, y + 0.35, z0, xb, base_top, z1, s, C, r=0.05)
    soft("chaise base", xc, y + 0.35, zc, xf + 0.1, base_top, z1, s, C, r=0.05)
    soft("arm", xf, base_top - 0.05, z0, xb, base_top + 0.95, z0 + 0.6, s, C, r=0.1)
    soft("chaise arm", xc, base_top - 0.05, z1 - 0.55, xb - 0.75, base_top + 0.7, z1, s, C, r=0.1)
    soft("back", xb - 0.8, base_top - 0.05, z0 + 0.6, xb, bt, z1, s, C, r=0.1)
    zs = [z0 + 0.6, z0 + 3.6, zc]
    for i in range(2):
        soft(f"seat {i}", xf + 0.05, base_top - 0.05, zs[i] + 0.03, xb - 0.8, st, zs[i + 1] - 0.03, s, C)
    soft("chaise seat", xc + 0.05, base_top - 0.05, zc + 0.03, xb - 0.8, st, z1 - 0.58, s, C)
    lean = math.radians(72)
    ct = st + 0.75
    for i, (pz, mat, rz) in enumerate(((z0 + 1.3, M.ivoryBoucle, 0.12), (z0 + 4.4, M.terracotta, -0.08),
                                       (z0 + 5.7, M.beigeLinen, 0.1), (z1 - 1.3, M.ivoryBoucle, -0.15))):
        pillow(f"cushion {i}", 1.6 * FT, 1.6 * FT, 0.16, V(xb - 1.05, ct, pz), (lean, 0, rz), mat, C)
    # a knitted throw over the chaise's arm, lying on the seat and falling to the floor on the glass side
    at = base_top + 0.7
    throw_profile(C, M, [(zc + 0.9, st + 0.04), (z1 - 0.7, st + 0.06), (z1 - 0.58, at - 0.1), (z1 - 0.45, at + 0.05),
                         (z1 - 0.1, at + 0.06), (z1 + 0.04, at - 0.2), (z1 + 0.07, at - 0.9), (z1 + 0.1, y + 0.6)],
                  (xc + xf) / 2 - 0.3, 2.0, along_x=True)


def throw_profile(C, M, pts, zc, width, along_x=False):
    """a knit throw: a draped profile (u, y) swept across `width` feet. The profile's u is plan x and the sweep runs
    along plan z centred on zc; with along_x the profile's u is plan z and the sweep runs along plan x centred on zc."""
    bm = bmesh.new()
    rows = []
    for k, ww in enumerate((zc - width / 2, zc - width / 6, zc + width / 6, zc + width / 2)):
        sag = 0.03 if k in (1, 2) else 0.0
        row = []
        for i, (pu, py) in enumerate(pts):
            yy = py - sag * (0.5 if i in (0, len(pts) - 1) else 1)
            row.append(bm.verts.new(V(ww, yy, pu) if along_x else V(pu, yy, ww)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for i in range(len(pts) - 1):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    ob = mesh_obj("throw", bm, [M.knit], C, smooth=True)
    box_uv(ob.data)
    sol = ob.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.015
    sol.offset = 1.0
    sub = ob.modifiers.new("soft", "SUBSURF")
    sub.levels = sub.render_levels = 2
    return ob


def throw(C, M, xc, ytop, zc, width_ft):
    """a knit throw folded over the sofa arm: an arch across the arm (plan z), running along plan x"""
    bm = bmesh.new()
    segs = 18
    rows = []
    for xs in (-width_ft / 2, width_ft / 2):
        row = []
        for i in range(segs + 1):
            a = math.pi * i / segs
            zz = zc + math.cos(a) * 0.55          # 0.55 ft each side of the arm's centre line
            yy = ytop + 0.04 - (1 - math.sin(a)) * 0.9   # down the sides
            row.append(bm.verts.new(V(xc + xs, yy, zz)))
        rows.append(row)
    for i in range(segs):
        bm.faces.new((rows[0][i], rows[0][i + 1], rows[1][i + 1], rows[1][i]))
    ob = mesh_obj("throw", bm, [M.knit], C, smooth=True)
    box_uv(ob.data)
    sol = ob.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.018
    sub = ob.modifiers.new("soft", "SUBSURF")
    sub.levels = sub.render_levels = 2
    return ob


def books(C, M, loc, rot, n=3):
    cols = [(0.55, 0.5, 0.42), (0.12, 0.12, 0.12), (0.45, 0.22, 0.1), (0.7, 0.68, 0.62)]
    z = 0.0
    for i in range(n):
        w, d, t = 0.30 - i * 0.03, 0.23 - i * 0.02, 0.025 + 0.008 * (i % 2)
        m = M.principled(f"book {i}", cols[i % 4], 0.6)[0]
        rbox(f"book {i}", (w, d, t), Vector(loc) + Vector((0, 0, z + t / 2)), m, C, bevel=0.002, segs=1,
             rot=(0, 0, rot + i * 0.12))
        z += t


def flowers(C, M, top):
    """a loose bunch of white blooms on curved stems coming out of a vase mouth at `top`"""
    import random
    rnd = random.Random(11)
    top = Vector(top)
    for i in range(9):
        a = rnd.uniform(0, 6.28)
        lean = rnd.uniform(0.15, 0.55)
        h = rnd.uniform(0.22, 0.38)
        end = top + Vector((math.cos(a) * lean * h, math.sin(a) * lean * h, h))
        d = end - top
        st = cyl(f"stem {i}", 0.0025, d.length, (top + end) / 2, M.stem, C, verts=6, smooth=False)
        st.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        for j in range(6):
            o = Vector((rnd.uniform(-0.03, 0.03), rnd.uniform(-0.03, 0.03), rnd.uniform(-0.01, 0.025)))
            sphere(f"bloom {i}.{j}", rnd.uniform(0.012, 0.02), end + o, M.flowerW, C, seg=10)
    for i in range(6):
        a = i * 1.05
        leaf = sphere(f"leaf {i}", 0.06, top + Vector((math.cos(a) * 0.06, math.sin(a) * 0.06, 0.03)), M.leaf, C,
                      scale=(1.0, 0.35, 0.08), seg=12)
        leaf.rotation_euler = (0.0, -0.5, a)


def pot(C, M, loc, r, h, mat):
    """a tapered planter standing on loc (Blender metres), radius r at the top, height h; soil inside"""
    loc = Vector(loc)
    p = cyl("planter", r, h, loc + Vector((0, 0, h / 2)), mat, C, r2=r * 0.78, bevel=0.008)
    p.rotation_euler = (math.pi, 0, 0)
    cyl("soil", r * 0.95, 0.01, loc + Vector((0, 0, h - 0.03)), M.soil, C, verts=32)


def floor_lamp(C, M, lights, base):
    """a tripod floor lamp: teak legs, linen drum shade, warm bulb"""
    base = Vector(base)
    top = base + Vector((0, 0, 1.35))
    for i in range(3):
        a = i * 2.094 + 0.3
        foot = base + Vector((math.cos(a) * 0.28, math.sin(a) * 0.28, 0))
        d = top - foot
        leg = cyl(f"lamp leg {i}", 0.012, d.length, (foot + top) / 2, M.teak, C, verts=12, smooth=False)
        leg.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    sh = cyl("lamp shade", 0.24, 0.32, top + Vector((0, 0, 0.12)), M.lampshade, C, verts=48, smooth=True)
    me = sh.data
    bm = bmesh.new()
    bm.from_mesh(me)
    caps = [f for f in bm.faces if abs(f.normal.z) > 0.9]
    bmesh.ops.delete(bm, geom=caps, context="FACES")
    bm.to_mesh(me)
    bm.free()
    lights.point("floor lamp", top + Vector((0, 0, 0.1)), watts=4, kelvin=2700, radius=0.05)


# ------------------------------------------------------------------------------------------------- master bedroom
def style_master(plan, M, C, A, lights):
    """The first-floor master bedroom (plan x 13.125-25.125, z 2.75-18.75): beige walls, a sage wall behind the bed
    with an upholstered channel headboard and art, a teak platform bed, floating teak bedside tables with opal pendants,
    a teak wardrobe on the east wall, a tray ceiling with a cove, sheer + drape curtains, an ivory rug, a bench at the
    foot of the bed, books, branches, plants. Plan feet."""
    y = plan["levels"]["ff"]                         # 12.5
    c = plan["levels"]["roof"] - plan["slab"]        # 23.0
    x0, x1, z0, z1 = 13.125, 25.125, 2.75, 18.75
    # sage accent wall behind the bed (a paint layer on the north wall)
    pbox("sage wall", x1 - 0.02, y, z0 + 0.01, x1, c - 0.01, z1 - 0.01, M.sage, C, bevel=0.0, smooth=False)
    # upholstered channel headboard, beige boucle, on a teak base rail
    zc = 10.0
    hz0, hz1 = zc - 4.0, zc + 4.0
    n = 8
    for i in range(n):
        za = hz0 + (hz1 - hz0) * i / n
        soft(f"headboard channel {i}", x1 - 0.42, y + 0.9, za + 0.02, x1 - 0.06, y + 5.1, za + (hz1 - hz0) / n - 0.02,
             M.ivoryBoucle, C, r=0.1)
    pbox("headboard rail", x1 - 0.12, y + 0.6, hz0 - 0.1, x1 - 0.02, y + 5.25, hz1 + 0.1, M.teak, C, bevel=0.004, segs=1,
         smooth=False)
    # art above the headboard
    pbox("bed art frame", x1 - 0.1, y + 5.9, zc - 2.6, x1 - 0.02, y + 8.5, zc + 2.6, M.teak, C, bevel=0.004, segs=1, smooth=False)
    art = pbox("bed art", x1 - 0.12, y + 6.0, zc - 2.5, x1 - 0.1, y + 8.4, zc + 2.5, M.canvasArt2, C, bevel=0.0, smooth=False)
    uv_fit(art)
    # teak platform bed (king), mattress, duvet, pillows, a throw across the foot
    bx0, bx1, bz0, bz1 = 18.3, x1 - 0.42, zc - 3.15, zc + 3.15
    pbox("bed plinth", bx0 + 0.3, y, bz0 + 0.3, bx1 - 0.3, y + 0.5, bz1 - 0.3, M.black, C, bevel=0.004, segs=1, smooth=False)
    pbox("bed frame", bx0, y + 0.45, bz0, bx1, y + 1.05, bz1, M.teak, C, bevel=0.01, segs=2, smooth=False)
    soft("mattress", bx0 + 0.1, y + 1.0, bz0 + 0.12, bx1 - 0.05, y + 1.8, bz1 - 0.12, M.bedLinen, C, r=0.08)
    soft("duvet", bx0 - 0.05, y + 1.72, bz0 - 0.02, bx1 - 1.9, y + 1.98, bz1 + 0.02, M.bedLinen, C, r=0.12)
    soft("duvet fold", bx1 - 2.4, y + 1.9, bz0 + 0.05, bx1 - 1.75, y + 2.12, bz1 - 0.05, M.bedLinen, C, r=0.1)
    throw_profile(C, M, [(bx0 + 0.15, y + 1.98), (bx0 - 0.05, y + 1.85), (bx0 - 0.12, y + 1.2)], zc, 6.9)
    soft("bed runner", bx0 + 0.3, y + 1.97, bz0 - 0.1, bx0 + 1.6, y + 2.05, bz1 + 0.1, M.knit, C, r=0.03)
    lean = math.radians(68)
    # euro shams upright against the headboard, sleeping pillows leaning low in front of them
    for i, pz in enumerate((zc - 1.5, zc + 1.5)):
        pillow(f"bed sham {i}", 2.1 * FT, 1.9 * FT, 0.17, V(bx1 - 0.3, y + 1.85 + 0.85, pz), (math.radians(78), 0, 0),
               M.beigeLinen, C)
        pillow(f"bed pillow {i}", 2.3 * FT, 1.5 * FT, 0.14, V(bx1 - 1.0, y + 1.85 + 0.42, pz), (math.radians(40), 0, 0),
               M.bedLinen, C)
    pillow("bed cushion sage", 1.4 * FT, 1.4 * FT, 0.15, V(bx1 - 1.55, y + 2.45, zc - 0.6), (math.radians(60), 0, 0.08),
           M.sageBoucle, C)
    pillow("bed lumbar", 1.8 * FT, 0.9 * FT, 0.13, V(bx1 - 1.75, y + 2.25, zc + 0.55), (math.radians(55), 0, -0.05),
           M.terracotta, C)
    # floating teak bedside tables, opal pendants on long drops, books, branches, a plant
    for side, (za, zb) in enumerate(((bz0 - 2.0, bz0 - 0.35), (bz1 + 0.35, bz1 + 2.0))):
        pbox(f"bedside {side}", x1 - 1.55, y + 1.5, za, x1 - 0.02, y + 2.15, zb, M.teak, C, bevel=0.006, segs=2, smooth=False)
        emissive_strip(f"bedside glow {side}", V(x1 - 0.8, y + 1.48, za + 0.15), V(x1 - 0.8, y + 1.48, zb - 0.15), 0.03, M.led, C,
                       normal=(0, 0, -1))
        zm = (za + zb) / 2
        sphere(f"bed pendant {side}", 0.55 * FT / 2, V(x1 - 0.9, y + 4.6, zm), M.opal, C)
        pcyl(f"bed pendant cap {side}", x1 - 0.9, y + 4.6 + 0.24, zm, 0.1, 0.14, M.brass, C, verts=24)
        cyl(f"bed pendant cord {side}", 0.002, (c - y - 4.9) * FT, V(x1 - 0.9, (y + 4.9 + c) / 2, zm), M.black, C, verts=6,
            smooth=False)
        top = y + 2.15
        if side == 0:
            books(C, M, V(x1 - 0.8, top, zm - 0.1), 0.2, n=2)
            A.place("ceramic_vase_04", V(x1 - 0.7, top, zm + 0.45), 0, c=C, scale=0.9)
            branches(C, M, V(x1 - 0.7, top, zm + 0.45) + Vector((0, 0, 0.3)))
        else:
            books(C, M, V(x1 - 0.85, top, zm + 0.2), -0.3, n=3)
            pot(C, M, V(x1 - 0.75, top, zm - 0.35), 0.1, 0.16, M.ceramicT)
            A.place("fern_02", V(x1 - 0.75, top + 0.15, zm - 0.35), 0.4, c=C, scale=0.35, variant="_b")
    # ivory rug under the bed, bench at the foot
    pbox("bedroom rug", 15.4, y, zc - 4.7, 23.8, y + 0.05, zc + 4.7, M.rugIvory, C, bevel=0.006, segs=2, smooth=False)
    pbox("bench frame", 16.7, y + 1.2, zc - 2.1, 17.9, y + 1.35, zc + 2.1, M.teak, C, bevel=0.006, segs=2, smooth=False)
    for zz in (zc - 1.9, zc + 1.75):
        for xx in (16.8, 17.65):
            pbox("bench leg", xx, y, zz, xx + 0.15, y + 1.2, zz + 0.15, M.teak, C, bevel=0.003, segs=1, smooth=False)
    soft("bench cushion", 16.72, y + 1.33, zc - 2.05, 17.88, y + 1.62, zc + 2.05, M.beigeLinen, C, r=0.08)
    books(C, M, V(17.3, y + 1.62, zc + 1.2), 0.3, n=2)
    # teak wardrobe on the east wall, x 14.9 .. 21.9, with long black pulls
    wz = z1 - 2.05
    pbox("wardrobe", 14.9, y, wz, 21.9, y + 8.4, z1, M.teakClad, C, bevel=0.005, segs=1, smooth=False)
    pbox("wardrobe plinth", 14.95, y, wz - 0.02, 21.85, y + 0.3, wz + 0.1, M.black, C, bevel=0.0, smooth=False)
    for i in range(1, 4):
        xx = 14.9 + 7.0 * i / 4
        pbox("wardrobe joint", xx - 0.015, y + 0.3, wz - 0.01, xx + 0.015, y + 8.4, wz + 0.02, M.black, C, bevel=0.0, smooth=False)
        pbox("wardrobe pull", xx - 0.12, y + 3.0, wz - 0.06, xx - 0.06, y + 5.2, wz, M.black, C, bevel=0.003, segs=1)
    # tray ceiling with a cove, spots
    fc = MB("bedroom tray ceiling", C)
    band, d0, d1 = 1.6, c - 0.75, c - 0.5
    # four bands that meet without overlapping (overlapping coplanar faces render black)
    for (a1, b1, a2, b2) in ((x0, z0, x1, z0 + band), (x0, z1 - band, x1, z1), (x0, z0 + band, x0 + band, z1 - band),
                             (x1 - band, z0 + band, x1, z1 - band)):
        fc.box(a1 + 0.01, d0, b1 + 0.01, a2 - 0.01, d1, b2 - 0.01, M.ceiling)
    fc.finish()
    e = band + 0.08
    for (xa, za, xb, zb) in ((x0 + e, z0 + e, x1 - e, z0 + e), (x0 + e, z1 - e, x1 - e, z1 - e), (x0 + e, z0 + e, x0 + e, z1 - e),
                             (x1 - e, z0 + e, x1 - e, z1 - e)):
        emissive_strip("bedroom cove", V(xa, d1 + 0.01, za), V(xb, d1 + 0.01, zb), 0.025, M.led, C, normal=(0, 0, 1))
    lens = M.emit("spot lens", 3000, 60.0)
    for i, (sx, sz) in enumerate(((x0 + 0.8, 7.0), (x0 + 0.8, 14.0), (20.0, z1 - 0.8), (20.0, z0 + 0.8))):
        pcyl(f"bedroom spot {i}", sx, d0 - 0.03, sz, 0.12, 0.03, lens, C, verts=20)
        lights.spot(f"bedroom spot {i}", V(sx, d0 - 0.15, sz), (0, 0, -1), watts=45, kelvin=3000, angle=35, blend=0.5, radius=0.015)
    # sheer + drape curtains on the rear window (west wall, z = 2.75)
    curtain(C, "bedroom sheer", M.sheer, 15.5, 20.0, 3.05, y + 0.05, c - 0.55, amp=0.08, wave=0.4)
    curtain(C, "bedroom drape a", M.drape, 13.4, 15.6, 3.25, y + 0.03, c - 0.55, amp=0.15, wave=0.6)
    curtain(C, "bedroom drape b", M.drape, 21.0, 22.4, 3.25, y + 0.03, c - 0.55, amp=0.15, wave=0.6)
    tr = MB("bedroom curtain track", C)
    tr.box(13.3, c - 0.6, 2.9, 24.4, c - 0.52, 3.4, M.black)
    tr.finish()
    # a plant in the corner by the window, a lounge chair would crowd the room: a plant and a floor vase
    # a tall teak unit in the corner beside the window (the main wardrobe is on the east wall)
    pbox("tall unit", 22.6, y, z0, x1 - 0.02, y + 8.4, z0 + 2.0, M.teakClad, C, bevel=0.005, segs=1, smooth=False)
    pbox("tall unit joint", 23.85, y + 0.3, z0 + 2.0, 23.88, y + 8.4, z0 + 2.02, M.black, C, bevel=0.0, smooth=False)
    for zz in (23.55, 24.2):
        pbox("tall unit pull", zz, y + 3.0, z0 + 2.0, zz + 0.06, y + 5.2, z0 + 2.06, M.black, C, bevel=0.003, segs=1)
    pot(C, M, V(14.4, y, 4.3), 0.22, 0.5, M.potStone)
    A.place("pachira_aquatica_01", V(14.4, y + 1.64, 4.3), 1.2, c=C, height=1.2, variant="leaves_c")
    # outside the rear window: a tree in the back yard (seen through the sheer)
    A.place("island_tree_02", V(23.0, 0.0, -11.0), 2.6, c=C, scale=1.6)


def branches(C, M, top, n=5, h=(0.3, 0.5)):
    """a few bare, slightly crooked branches with tiny leaves, standing in a vase whose mouth is at `top`"""
    import random
    rnd = random.Random(int(top.x * 100) % 997)
    top = Vector(top)
    for i in range(n):
        a = rnd.uniform(0, 6.28)
        p = top.copy()
        length = rnd.uniform(*h)
        lean = rnd.uniform(0.15, 0.45)
        for k in range(4):
            d = Vector((math.cos(a) * lean, math.sin(a) * lean, 1.0)).normalized() * (length / 4)
            d += Vector((rnd.uniform(-0.03, 0.03), rnd.uniform(-0.03, 0.03), 0))
            q = p + d
            seg = cyl(f"branch {i}.{k}", 0.004 * (1 - k * 0.2), d.length, (p + q) / 2, M.pot, C, verts=6, smooth=False)
            seg.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
            if k >= 1:
                for j in range(2):
                    leaf = sphere(f"twig leaf {i}.{k}.{j}", 0.018, q + Vector((rnd.uniform(-0.03, 0.03), rnd.uniform(-0.03, 0.03), 0)),
                                  M.leaf, C, scale=(1.0, 0.45, 0.12), seg=8)
                    leaf.rotation_euler = (rnd.uniform(0, 1), 0, rnd.uniform(0, 6.28))
            p = q
            a += rnd.uniform(-0.6, 0.6)


# ------------------------------------------------------------------------------------------------- dining + kitchen
def style_kitchen(plan, M, C, A, lights):
    """Ground-floor dining (plan x 15.125-25.125, z 19.125-32.75) and island kitchen (x 4.75-14.75, z 24.5-35.75):
    beige walls, sage lacquered shutters, light quartz tops and backsplash, a teak island base, brass dome pendants
    over the island, a linear pendant over the teak table, upholstered sand chairs, a taupe rug, styled counters."""
    y = plan["levels"]["gf"]                         # 1.5
    c = plan["levels"]["ff"] - plan["slab"]          # 12.0
    sage, q = M.sageShutter, M.quartz
    # ---- south run (under the high window) and front run (along the front wall), sage shutters, quartz top
    runs = [("south", 4.75, 24.6, 6.75, 35.75), ("front", 6.75, 33.75, 13.9, 35.75)]
    for name, xa, za, xb, zb in runs:
        pbox(f"{name} plinth", xa, y, za, xb - 0.12, y + 0.33, zb, M.black, C, bevel=0.0, smooth=False)
        pbox(f"{name} base", xa, y + 0.33, za, xb, y + 2.85, zb, sage, C, bevel=0.004, segs=1, smooth=False)
        pbox(f"{name} top", xa, y + 2.85, za - (0.05 if name == "south" else 0), xb + 0.08, y + 3.0, zb, q, C, bevel=0.006,
             segs=2, smooth=False)
    # shutter joints and pulls
    for zz in [24.6 + 2.0 * i for i in range(1, 6)]:
        pbox("joint", 6.74, y + 0.4, zz - 0.012, 6.76, y + 2.8, zz + 0.012, M.black, C, bevel=0.0, smooth=False)
    for xx in [6.75 + 2.0 * i for i in range(1, 4)]:
        pbox("joint", xx - 0.012, y + 0.4, 33.74, xx + 0.012, y + 2.8, 33.76, M.black, C, bevel=0.0, smooth=False)
    pbox("pull rail", 6.76, y + 2.62, 24.7, 6.8, y + 2.66, 35.6, M.brass, C, bevel=0.0, smooth=False)
    # backsplash (quartz) and wall units with an under-cabinet strip; the window over the sink stays clear
    pbox("backsplash", 4.75, y + 3.0, 24.6, 4.8, y + 5.0, 35.75, q, C, bevel=0.0, smooth=False)
    pbox("backsplash front", 6.8, y + 3.0, 35.7, 13.9, y + 5.0 if False else y + 3.6, 35.75, q, C, bevel=0.0, smooth=False)
    for za, zb in ((24.6, 27.0), (32.5, 35.75)):
        pbox("wall unit", 4.75, y + 5.2, za, 5.95, y + 7.9, zb, sage, C, bevel=0.004, segs=1, smooth=False)
        emissive_strip("under-cabinet", V(5.7, y + 5.18, za + 0.1), V(5.7, y + 5.18, zb - 0.1), 0.03, M.led, C, normal=(0, 0, -1))
    # open teak shelf under the window head, beside it
    pbox("teak shelf", 4.75, y + 5.6, 27.2, 5.6, y + 5.7, 27.25 + 0.0, M.teak, C, bevel=0.0, smooth=False) if False else None
    # sink, brass tap, hob
    pbox("sink", 4.95, y + 2.86, 28.9, 6.45, y + 3.005, 30.9, M.black, C, bevel=0.01, segs=1, smooth=False)
    tap = Vector(V(5.05, y + 3.0, 29.9))
    cyl("tap", 0.015, 0.33, tap + Vector((0, 0, 0.165)), M.brass, C, verts=16)
    sp = cyl("tap spout", 0.012, 0.2, tap + Vector((0, 0.09, 0.32)), M.brass, C, verts=16)
    sp.rotation_euler = (math.radians(90), 0, 0)
    pbox("hob", 9.2, y + 3.0, 34.2, 11.2, y + 3.02, 35.4, M.screen, C, bevel=0.005, segs=1, smooth=False)
    # styled counters: kettle, jars, a herb pot, chopping board, cookbooks
    cyl("kettle", 0.09, 0.2, V(5.6, y + 3.0, 33.6) + Vector((0, 0, 0.1)), M.steel, C, r2=0.07)
    for i, zz in enumerate((25.2, 25.6, 26.0)):
        cyl(f"jar {i}", 0.055, 0.16 + 0.04 * i, V(5.3, y + 3.0, zz) + Vector((0, 0, 0.08 + 0.02 * i)), M.ceramicW, C)
    pot(C, M, V(5.5, y + 3.0, 31.8), 0.08, 0.13, M.ceramicT)
    A.place("fern_02", V(5.5, y + 3.0 + 0.13, 31.8), 0.2, c=C, scale=0.3, variant="_b")
    pbox("board", 5.1, y + 3.0, 27.5, 6.2, y + 3.06, 28.4, M.teak, C, bevel=0.004, segs=1, smooth=False)
    books(C, M, V(12.9, y + 3.0, 34.9), 0.0, n=3)
    # ---- island: teak base, quartz top with a seating overhang on the dining side, three stools
    pbox("island base", 8.2, y + 0.3, 26.4, 11.0, y + 2.85, 31.2, M.teak, C, bevel=0.006, segs=2, smooth=False)
    pbox("island plinth", 8.3, y, 26.5, 10.9, y + 0.3, 31.1, M.black, C, bevel=0.0, smooth=False)
    pbox("island top", 8.0, y + 2.85, 26.2, 11.9, y + 3.0, 31.4, q, C, bevel=0.008, segs=2, smooth=False)
    for i, zz in enumerate((27.1, 28.8, 30.5)):
        pcyl(f"stool seat {i}", 12.6, y + 2.25, zz, 0.62, 0.22, M.beigeLinen, C, bevel=0.03)
        pcyl(f"stool post {i}", 12.6, y, zz, 0.06, 2.25, M.black, C, verts=12)
        pcyl(f"stool foot {i}", 12.6, y, zz, 0.45, 0.04, M.black, C)
        pcyl(f"stool ring {i}", 12.6, y + 0.8, zz, 0.42, 0.03, M.black, C)
    # island styling: a teak bowl of oranges, a vase of branches, a tray
    pcyl("fruit bowl", 9.6, y + 3.0, 27.6, 0.3, 0.22, M.teak, C, top_ft=0.55, bevel=0.01)
    orange = M.principled("orange", hexc("#D9822B"), 0.45)[0]
    import random
    rnd = random.Random(4)
    for i in range(6):
        a = i * 1.05
        sphere(f"orange {i}", 0.035, V(9.6, y + 3.25, 27.6) + Vector((math.cos(a) * 0.06, math.sin(a) * 0.06, 0.02 * (i % 2))), orange,
               C, seg=16)
    A.place("ceramic_vase_01", V(9.4, y + 3.0, 30.2), 0.0, c=C, scale=1.1)
    branches(C, M, V(9.4, y + 3.0, 30.2) + Vector((0, 0, 0.42)), n=6, h=(0.35, 0.6))
    # brass dome pendants over the island
    for zz in (27.4, 30.1):
        dome = sphere(f"island pendant {zz}", 0.2, V(9.9, y + 6.3, zz), M.brass, C, scale=(1, 1, 0.75))
        me = dome.data
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.02], context="VERTS")
        bm.to_mesh(me)
        bm.free()
        sol = dome.modifiers.new("thick", "SOLIDIFY")
        sol.thickness = 0.004
        sphere(f"island bulb {zz}", 0.045, V(9.9, y + 6.3, zz) + Vector((0, 0, 0.01)), M.emit("bulb", 2700, 60.0), C, seg=16)
        cyl(f"island cord {zz}", 0.002, (c - y - 6.3) * FT, V(9.9, (y + 6.3 + c) / 2, zz), M.black, C, verts=6, smooth=False)
        lights.spot(f"island pendant {zz}", V(9.9, y + 6.25, zz), (0, 0, -1), watts=40, kelvin=2700, angle=90, blend=0.8,
                    radius=0.04)
    # ---- dining: teak table for six, sand upholstered chairs, taupe rug, linear pendant, styled table
    tx, tz, w, l = 20.1, 25.8, 3.4, 6.6
    rug(C, M, tx - 4.3, y, tz - 5.4, tx + 4.3, tz + 5.4)
    pbox("dining top", tx - w / 2, y + 2.35, tz - l / 2, tx + w / 2, y + 2.55, tz + l / 2, M.teak, C, bevel=0.006, segs=2,
         smooth=False)
    for sx in (-1, 1):
        for sz in (-1, 1):
            lx, lz = tx + sx * (w / 2 - 0.45), tz + sz * (l / 2 - 0.45)
            pbox("dining leg", lx - 0.16, y + 0.06, lz - 0.16, lx + 0.16, y + 2.35, lz + 0.16, M.teak, C, bevel=0.004, segs=1,
                 smooth=False)
    sand = M.cloth("sand upholstery", hexc("#CBBBA3"), folder="cotton_jersey", size=0.35, normal=0.6, sheen=0.4, rough=0.9)
    for i in range(3):
        z = tz - l / 2 + l * (i + 0.5) / 3
        for s_ in (-1, 1):
            cx = tx + s_ * (w / 2 + 0.85)
            soft("chair seat", cx - 0.78, y + 1.35, z - 0.78, cx + 0.78, y + 1.65, z + 0.78, sand, C, r=0.06)
            soft("chair back", cx + s_ * 0.66 - 0.12, y + 1.6, z - 0.75, cx + s_ * 0.66 + 0.12, y + 3.0, z + 0.75, sand, C, r=0.08)
            for lx in (-0.62, 0.62):
                for lz in (-0.62, 0.62):
                    pbox("chair leg", cx + lx - 0.05, y + 0.06, z + lz - 0.05, cx + lx + 0.05, y + 1.38, z + lz + 0.05, M.teak, C,
                         bevel=0.0, smooth=False)
    pbox("table runner", tx - 0.55, y + 2.55, tz - 2.9, tx + 0.55, y + 2.565, tz + 2.9, M.beigeLinen, C, bevel=0.0, smooth=False)
    A.place("ceramic_vase_04", V(tx - 0.2, y + 2.565, tz - 1.6), 0.0, c=C, scale=0.9)
    branches(C, M, V(tx - 0.2, y + 2.565, tz - 1.6) + Vector((0, 0, 0.3)), n=5, h=(0.3, 0.45))
    pcyl("table bowl", tx, y + 2.565, tz + 0.2, 0.3, 0.2, M.ceramicT, C, top_ft=0.55, bevel=0.01)
    for i in range(4):
        a = i * 1.57 + 0.4
        sphere(f"mango {i}", 0.045, V(tx, y + 2.8, tz + 0.2) + Vector((math.cos(a) * 0.05, math.sin(a) * 0.05, 0.01 * i)),
               M.principled("mango", hexc("#E0A43A"), 0.45)[0], C, scale=(1.25, 1, 1), seg=16)
    # linear pendant over the table
    pbox("linear pendant", tx - 0.12, y + 6.1, tz - 2.6, tx + 0.12, y + 6.32, tz + 2.6, M.black, C, bevel=0.01, segs=2, smooth=False)
    emissive_strip("linear pendant light", V(tx, y + 6.09, tz - 2.5), V(tx, y + 6.09, tz + 2.5), 0.05, M.led, C, normal=(0, 0, -1))
    for zz in (tz - 2.3, tz + 2.3):
        cyl("pendant wire", 0.0015, (c - y - 6.32) * FT, V(tx, (y + 6.32 + c) / 2, zz), M.black, C, verts=6, smooth=False)
    lights.area("table light", V(tx, y + 6.05, tz), size=(5.0 * FT, 0.06), watts=30, kelvin=2700, aim=(0, 0, -1))
    # dining tray ceiling with a cove, spots
    fc = MB("dining tray ceiling", C)
    for (a1, b1, a2, b2) in ((15.13, 19.13, 25.12, 20.5), (15.13, 31.4, 25.12, 32.74), (15.13, 20.5, 16.5, 31.4),
                             (23.75, 20.5, 25.12, 31.4)):
        fc.box(a1, c - 0.6, b1, a2, c - 0.35, b2, M.ceiling)
    fc.finish()
    for (xa, za, xb, zb) in ((16.6, 20.6, 23.65, 20.6), (16.6, 31.3, 23.65, 31.3), (16.6, 20.6, 16.6, 31.3), (23.65, 20.6, 23.65, 31.3)):
        emissive_strip("dining cove", V(xa, c - 0.34, za), V(xb, c - 0.34, zb), 0.025, M.led, C, normal=(0, 0, 1))
    lens = M.emit("spot lens", 3000, 60.0)
    for i, (sx, sz) in enumerate(((7.0, 26.0), (7.0, 32.0), (12.5, 33.0), (12.5, 25.5), (15.8, 25.8), (24.4, 25.8))):
        yy = c - 0.6 if sx > 15 else c
        pcyl(f"kitchen spot {i}", sx, yy - 0.03, sz, 0.12, 0.03, lens, C, verts=20)
        lights.spot(f"kitchen spot {i}", V(sx, yy - 0.15, sz), (0, 0, -1), watts=45, kelvin=3000, angle=35, blend=0.5, radius=0.015)
    # dining wall beside the kitchen passage: teak sideboard, large art, a lamp; plants
    pbox("sideboard", 15.13, y + 0.5, 19.6, 16.55, y + 2.6, 24.1, M.teak, C, bevel=0.006, segs=2, smooth=False)
    emissive_strip("sideboard glow", V(15.9, y + 0.48, 19.8), V(15.9, y + 0.48, 23.9), 0.03, M.led, C, normal=(0, 0, -1))
    pbox("dining art frame", 15.13, y + 3.6, 20.0, 15.22, y + 7.6, 23.7, M.black, C, bevel=0.003, segs=1, smooth=False)
    art = pbox("dining art", 15.22, y + 3.7, 20.1, 15.24, y + 7.5, 23.6, M.canvasArt3, C, bevel=0.0, smooth=False)
    uv_fit(art)
    A.place("ceramic_vase_04", V(15.8, y + 2.6, 23.4), 0.2, c=C, scale=1.2)
    books(C, M, V(15.8, y + 2.6, 20.6), 0.1, n=3)
    pot(C, M, V(16.1, y, 31.9), 0.26, 0.5, M.potStone)
    A.place("pachira_aquatica_01", V(16.1, y + 1.64, 31.9), 0.3, c=C, height=1.6, variant="leaves_d")
    A.place("pachira_aquatica_01", V(16.1, y + 1.64, 31.9), 0.3, c=C, height=1.1, variant="bark_d")
    # the covered pebble court beyond the dining slider: warm uplights on its stone wall and its tree
    for zx in (17.0, 21.0, 24.0):
        lights.spot(f"court uplight {zx}", V(zx, 1.05, 37.4), (0, -0.25, 1), watts=35, kelvin=2700, angle=50, blend=0.7, radius=0.02)
    lights.spot("court tree light", V(22.0, 1.05, 34.6), (0.3, 0.2, 1), watts=25, kelvin=2700, angle=50, blend=0.7, radius=0.02)
    A.place("modern_wooden_cabinet", V(50.5, y, 27.7), 0, c=C)        # foyer console (from the app)
    A.place("potted_plant_04", V(50.4, y, 30.0), 0, c=C)


# ------------------------------------------------------------------------------------------------- exterior styling
def style_exterior(plan, M, C, A, lights):
    y = plan["levels"]["gf"]
    # trees: on the near footpath beside the plot, in the neighbour's yard to the south, and across the road
    # (the ones across the road cast no shadow, so the low morning sun still reaches the front: a render cheat)
    A.place("island_tree_02", V(67.0, 0.4, 44.0), 2.2, c=C, scale=1.35)
    A.place("island_tree_02", V(7.0, 0.4, 44.0), 0.7, c=C, scale=1.25)
    A.place("island_tree_02", V(-6.0, 0.0, 30.0), 1.0, c=C, scale=1.5)
    for i, (tx, tz, sc) in enumerate(((22.0, 92.0, 1.6), (40.0, 95.0, 1.8), (55.0, 90.0, 1.4), (8.0, 96.0, 1.7))):
        t = A.place("island_tree_02", V(tx, 0.0, tz), i * 1.7, c=C, scale=sc)
        if t:
            t.visible_shadow = False
    # neighbour's compound wall across the road, hedge behind it
    nb = MB("neighbour wall", C)
    nb.box(-80, 0.0, 84.0, 150, 5.0, 84.6, [M.paint, M.paint, M.coping, M.paint, M.paint, M.paint])
    nb.box(-80, 0.0, 84.6, 150, 6.5, 86.5, M.hedge)
    nb.finish()
    # hedges inside the front compound wall
    hedge = MB("hedges", C)
    hedge.box(0.3, 0.05, 38.9, 14.5, 4.8, 39.9, M.hedge)      # tall enough to show over the 3.5 ft wall
    hedge.box(25.6, 0.05, 38.6, 43.2, 4.3, 39.9, M.hedge)
    hedge.box(48.7, 0.05, 38.6, 51.9, 4.3, 39.9, M.hedge)
    ho = hedge.finish()
    # cells of about 15 cm on every side: square enough that the displacement below cannot fold the surface over
    # itself (long thin cells did, and a real-time renderer shows a folded cell as a hole)
    bm = bmesh.new()
    bm.from_mesh(ho.data)
    for axis in range(3):
        todo = {}
        for e in bm.edges:
            d = e.verts[1].co - e.verts[0].co
            if abs(d[axis]) > 0.999 * d.length and d.length > 0.2:
                todo.setdefault(int(round(d.length / 0.15)) - 1, []).append(e)
        for cuts, edges in todo.items():
            if cuts > 0:
                bmesh.ops.subdivide_edges(bm, edges=edges, cuts=cuts, use_grid_fill=True)
    bm.to_mesh(ho.data)
    bm.free()
    tex = bpy.data.textures.new("hedge noise", "CLOUDS")
    tex.noise_scale = 0.12
    md = ho.modifiers.new("disp", "DISPLACE")
    md.texture = tex
    md.strength = 0.12
    md.texture_coords = "GLOBAL"
    sm = ho.modifiers.new("smooth", "SMOOTH")
    sm.factor = 0.5
    sm.iterations = 3
    for p in ho.data.polygons:
        p.use_smooth = True
    # a grass verge on the footpath along the plot
    verge = MB("grass verge", C)
    verge.box(-6, 0.4, 41.3, 70, 0.46, 43.4, [M.concrete, M.concrete, M.lawn, M.lawn, M.lawn, M.lawn])
    verge.finish()
    # flowering shrubs in front of the hedges
    import random
    rnd = random.Random(5)
    for x in [1.5 + i * 1.3 for i in range(10)] + [26.5 + i * 1.4 for i in range(12)]:
        A.place("shrub_03", V(x, 0.05, 38.5 + rnd.uniform(-0.2, 0.1)), rnd.uniform(0, 6.28), c=C, scale=rnd.uniform(2.2, 3.0),
                variant=rnd.choice("ab"))
    # the car in the parking, nose toward the gate
    car(C, M, V(55.6, 0.25, 36.6), yaw=math.radians(-15))
    # warm lights: uplights washing the stone and the teak fins, lanterns on the gate pillars (about 600 lm, 40 deg)
    for x in (16.5, 19.5, 22.5):
        lights.spot(f"uplight court {x}", V(x, 0.2, 38.95), (-0.25, 0, 1), watts=30, kelvin=2700, angle=40, blend=0.7,
                    radius=0.02)
    for i in range(0, 9, 2):
        x = 27.6 + i * (12.8 / 8)
        lights.spot(f"uplight fin {i}", V(x, 0.15, 38.0), (-0.2, 0, 1), watts=30, kelvin=2700, angle=30, blend=0.7, radius=0.02)
    for x in (43.8, 48.9, 51.9, 63.6):       # opal globe lights on the gate piers
        sphere(f"pier globe {x}", 0.15, V(x, 4.6, 40.25) + Vector((0, 0, 0.15)), M.opal, C)
    lights.spot("porch", V(47.75, y + 9.2, 33.0), (0, 0, -1), watts=30, kelvin=2700, angle=70, blend=0.6, radius=0.03)
    # balcony soffit over the parking: teak slats with 2700 K downlights about 1 m apart (brief 4.1)
    ffc = plan["levels"]["ff"] - plan["slab"]
    sof = MB("parking soffit teak", C)
    x = 52.15
    while x + 0.25 < 63.4:
        sof.box(x, ffc - 0.35, 31.6, x + 0.25, ffc - 0.2, 39.95, M.teak)
        x += 0.33
    sof.box(52.0, ffc - 0.2, 31.5, 63.5, ffc, 40.0, M.black)
    sof.finish()
    lens = M.emit("soffit lens", 2700, 60.0)
    for sx in (54.5, 58.0, 61.5):
        for sz in (33.5, 37.0):
            pcyl("soffit spot", sx, ffc - 0.38, sz, 0.1, 0.03, lens, C, verts=16)
            lights.spot("soffit spot", V(sx, ffc - 0.45, sz), (0, 0, -1), watts=45, kelvin=2700, angle=40, blend=0.5,
                        radius=0.015)
    # up/down wall lights on the gate piers' inner faces and beside the main door
    cylm = M.black
    for (wx, wy, wz) in ((44.3, y + 6.0, 31.65), (43.8, 3.4, 39.72), (51.9, 3.4, 39.72)):
        pcyl("wall light", wx, wy - 0.4, wz, 0.12, 0.8, cylm, C, verts=24)
        lights.spot("wall light up", V(wx, wy + 0.45, wz - 0.15), (0, 0, 1), watts=15, kelvin=3000, angle=25, blend=0.4, radius=0.01)
        lights.spot("wall light down", V(wx, wy - 0.45, wz - 0.15), (0, 0, -1), watts=15, kelvin=3000, angle=25, blend=0.4,
                    radius=0.01)


def loft(name, stations, mat, C, sub=2, bevel=0.0):
    """a closed body lofted through cross-sections: stations = [(x, [(y, z), ...]), ...] (same count each). Smooth
    with sub > 0; with sub = 0 and a bevel it keeps its exact size and gets rounded edges (flat panes of glass)"""
    bm = bmesh.new()
    loops = [[bm.verts.new((x, yy, zz)) for yy, zz in sec] for x, sec in stations]
    n = len(loops[0])
    for a, b in zip(loops, loops[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(loops[0][::-1])
    bm.faces.new(loops[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_obj(name, bm, [mat], C, smooth=True)
    box_uv(ob.data)
    if sub:
        md = ob.modifiers.new("smooth", "SUBSURF")
        md.levels = md.render_levels = sub
    elif bevel > 0:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = 3
        md.limit_method = "ANGLE"
        md.angle_limit = math.radians(15)
        md = ob.modifiers.new("wn", "WEIGHTED_NORMAL")
        md.keep_sharp = True
    return ob


def car(C, M, nose, yaw=0.0):
    """a dark modern SUV (4.6 m), lofted and subdivided; front bumper at `nose` (Blender metres), pointing +X (to
    the road), centred on nose.y + 0.93; blank plates"""
    L, W = 4.6, 1.86
    hw = W / 2
    parts = []

    def sec(zb, zt, w, shoulder=0.12):
        w = w * hw
        return [(-w * 0.96, zb), (-w, zb + 0.18), (-w, zt - shoulder), (-w * 0.9, zt), (w * 0.9, zt), (w, zt - shoulder),
                (w, zb + 0.18), (w * 0.96, zb)]

    body = loft("car body", [(0.0, sec(0.42, 0.92, 0.9)), (0.12, sec(0.34, 1.0, 0.98)), (0.9, sec(0.3, 1.04, 1.0)),
                             (3.2, sec(0.3, 1.02, 1.0)), (4.05, sec(0.32, 0.92, 0.97)), (4.5, sec(0.36, 0.8, 0.92)),
                             (4.6, sec(0.42, 0.7, 0.85))], M.carPaint, C)
    parts.append(body)
    # wheel arches cut out of the body
    for wx in (0.95, 3.75):
        cut = cyl("arch cut", 0.43, W + 0.4, Vector((wx, 0, 0.36)), M.black, C, rot=(R, 0, 0), verts=32, smooth=False)
        cut.hide_render = True
        cut.hide_viewport = True
        bo = body.modifiers.new("arch", "BOOLEAN")
        bo.object = cut
        bo.operation = "DIFFERENCE"
        bo.solver = "EXACT"
        parts.append(cut)
        dark = cyl("arch liner", 0.42, W - 0.1, Vector((wx, 0, 0.36)), M.tyre, C, rot=(R, 0, 0), verts=32, smooth=False)
        parts.append(dark)
    # glass house + roof
    def gsec(zb, zt, wb, wt):
        return [(-wb * hw, zb), (-wt * hw, zt), (wt * hw, zt), (wb * hw, zb)]
    # (x runs from the tail, 0, to the nose, L: a steep tailgate, a long roof, a raked windscreen, then the bonnet)
    cab = loft("car cabin", [(0.48, gsec(0.98, 1.02, 0.88, 0.86)), (0.65, gsec(1.0, 1.24, 0.88, 0.8)),
                             (1.05, gsec(1.0, 1.6, 0.88, 0.75)), (2.85, gsec(1.0, 1.58, 0.88, 0.74)),
                             (3.55, gsec(1.0, 1.08, 0.86, 0.8))], M.tint, C, sub=0, bevel=0.03)
    parts.append(cab)
    roof = loft("car roof", [(1.0, gsec(1.585, 1.645, 0.76, 0.72)), (2.9, gsec(1.565, 1.625, 0.75, 0.71))], M.carPaint, C,
                sub=0, bevel=0.02)
    parts.append(roof)
    for wx in (0.95, 3.75):
        for yy in (-hw + 0.13, hw - 0.13):
            parts.append(cyl("tyre", 0.36, 0.25, Vector((wx, yy, 0.36)), M.tyre, C, rot=(R, 0, 0), bevel=0.05, verts=40))
            parts.append(cyl("rim", 0.23, 0.255, Vector((wx, yy, 0.36)), M.chrome, C, rot=(R, 0, 0), verts=10))
    head = M.emit("headlamp", 5500, 3.0)
    for yy in (-hw + 0.25, hw - 0.25):
        parts.append(rbox("headlight", (0.06, 0.42, 0.06), Vector((L - 0.06, yy, 0.86)), head, C, bevel=0.01, segs=1, smooth=False))
    parts.append(rbox("grille", (0.05, 1.0, 0.2), Vector((L - 0.01, 0, 0.6)), M.black, C, bevel=0.02, segs=2))
    parts.append(rbox("plate front", (0.02, 0.52, 0.12), Vector((L + 0.005, 0, 0.45)), M.white, C, bevel=0.005, segs=1))
    parts.append(rbox("taillight", (0.05, W - 0.3, 0.06), Vector((0.02, 0, 0.92)), M.emit("tail", 1200, 0.8), C, bevel=0.01,
                      segs=1, smooth=False))
    for yy in (-hw - 0.05, hw + 0.05):
        parts.append(rbox("mirror", (0.12, 0.16, 0.1), Vector((3.42, yy, 1.12)), M.carPaint, C, bevel=0.02, segs=2))
    piv = bpy.data.objects.new("car", None)
    piv.location = nose - Vector((L, -hw, 0)) if False else Vector((nose.x - L, nose.y + hw, nose.z))
    piv.rotation_euler = (0, 0, yaw)
    C.objects.link(piv)
    for o in parts:
        o.parent = piv
    return body


def extrude_profile(name, prof, width, mat, C):
    bm = bmesh.new()
    a = [bm.verts.new((x, 0, z)) for x, z in prof]
    b = [bm.verts.new((x, width, z)) for x, z in prof]
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    n = len(prof)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_obj(name, bm, [mat], C, smooth=False)
    box_uv(ob.data)
    return ob


# ====================================================================================================== lights
class Lights:
    def __init__(self, C):
        self.C = C

    def _obj(self, name, ld, loc):
        ob = bpy.data.objects.new(name, ld)
        ob.location = loc
        self.C.objects.link(ob)
        return ob

    def point(self, name, loc, watts, kelvin, radius=0.05):
        ld = bpy.data.lights.new(name, "POINT")
        ld.energy = watts
        ld.use_temperature = True
        ld.temperature = kelvin
        ld.shadow_soft_size = radius
        return self._obj(name, ld, loc)

    def spot(self, name, loc, direction, watts, kelvin, angle=60, blend=0.5, radius=0.02, z_off=0):
        ld = bpy.data.lights.new(name, "SPOT")
        ld.energy = watts
        ld.use_temperature = True
        ld.temperature = kelvin
        ld.spot_size = math.radians(angle)
        ld.spot_blend = blend
        ld.shadow_soft_size = radius
        ob = self._obj(name, ld, loc)
        ob.rotation_euler = (-Vector(direction)).to_track_quat("Z", "Y").to_euler()
        return ob

    def area(self, name, loc, size, watts, kelvin, aim=(0, 0, -1)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = watts
        ld.use_temperature = True
        ld.temperature = kelvin
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = size
        ob = self._obj(name, ld, loc)
        ob.rotation_euler = (-Vector(aim)).to_track_quat("Z", "Y").to_euler()
        return ob


def sun_direction(hour, day=30, lat=14.2):
    """unit vector toward the sun, Blender axes (X east, Y north, Z up); same model as src/env.js"""
    la = math.radians(lat)
    dec = math.radians(-23.44 * math.cos(2 * math.pi / 365 * (day + 10)))
    H = math.radians((hour - 12) * 15)
    alt = math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(H))
    az = math.atan2(-math.sin(H), math.tan(dec) * math.cos(la) - math.sin(la) * math.cos(H))
    north, east, up = math.cos(az) * math.cos(alt), math.sin(az) * math.cos(alt), math.sin(alt)
    return Vector((east, north, up)).normalized(), alt, az


def setup_world_and_sun(C, hour, day, strength, sky_strength, sun_angle=0.8):
    d, alt, az = sun_direction(hour, day)
    if strength is None:
        strength = sun_strength(math.degrees(alt))
    w = bpy.data.worlds.new("sky")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = alt
    sky.sun_rotation = az % (2 * math.pi)
    sky.altitude = 700.0                     # Chitradurga is about 730 m above sea level
    sky.air_density = 1.0
    sky.aerosol_density = 1.6                # a little haze
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = sky_strength
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])
    ld = bpy.data.lights.new("sun", "SUN")
    ld.energy = strength
    ld.angle = math.radians(sun_angle)
    ld.use_temperature = True
    # direct sun colour: about 3500 K at 10 deg up, 5000 K at 25 deg (more air mass, more red)
    ld.temperature = min(5200, max(3200, 3500 + (math.degrees(alt) - 10) * 100))
    ob = bpy.data.objects.new("sun", ld)
    ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    C.objects.link(ob)
    print(f"  sun: {hour:.2f} h solar, altitude {math.degrees(alt):.1f} deg, azimuth {math.degrees(az) % 360:.1f} deg, "
          f"{strength:.0f} W/m2, {ld.temperature:.0f} K")
    return ob


# ====================================================================================================== cameras + render
SHOTS = {
    # eye 1.2 m above the ground-floor finish, level camera (two-point perspective, lens shift for height);
    # solar time on 30 January (hour 8.0 solar = about 8:35 IST): sun 22.6 deg up, from the east-south-east
    "living": dict(pos=(33.5, 1.5 + 1.15 / FT, 19.4), look=(31.2, 1.5 + 1.15 / FT, 35.75), lens=20.0, shift_y=0.03,
                   hour=8.0, exposure=-1.3, sun=None, sky=1.0, wb=4200),
    # first-floor master bedroom, from the corner by the wardrobe, afternoon sun through the rear (west) window
    "master": dict(pos=(14.2, 12.5 + 1.3 / FT, 16.4), look=(23.6, 12.5 + 1.3 / FT, 5.2), lens=20.0, shift_y=0.06, hour=15.4,
                   exposure=-1.2, sun=None, sky=1.0, wb=4300),
    # from the dining room's north side, across the table, through the passage to the island kitchen
    "kitchen": dict(pos=(24.8, 1.5 + 1.2 / FT, 31.2), look=(9.5, 1.5 + 1.2 / FT, 23.0), lens=20.0, shift_y=0.07, hour=8.0,
                    exposure=-0.9, sun=None, sky=1.0, wb=4300),
    # from the far footpath, north-east of the plot, 0.9 m eye (low hero, brief 4.1; also keeps the sun's glint in the
    # upper glass behind the planter); low golden sun from behind the camera's left
    "front": dict(pos=(56.0, 0.4 + 0.9 / FT, 79.0), look=(42.0, 0.4 + 0.9 / FT, 36.0), lens=28.0, shift_y=0.17,
                  hour=7.25, exposure=-4.2, sun=None, sky=1.0, wb=5600, grade="AgX - Base Contrast"),
}


def sun_strength(alt_deg):
    """Sun lamp irradiance (W/m2, normal to the sun) that matches the sky texture's own sun disc at this elevation:
    measured on a white plane, 67 at 8.5 deg and 113 at 22.6 deg (multiple-scattering sky, 700 m, haze 1.6)."""
    return 67 + (113 - 67) * (alt_deg - 8.5) / (22.6 - 8.5)


def camera(shot):
    s = SHOTS[shot]
    cd = bpy.data.cameras.new(shot)
    cd.lens = s["lens"]
    cd.sensor_width = 36
    cd.shift_y = s["shift_y"]
    cd.clip_start = 0.05
    cd.clip_end = 500
    ob = bpy.data.objects.new("cam_" + shot, cd)
    bpy.context.scene.collection.objects.link(ob)
    p, t = V(*s["pos"]), V(*s["look"])
    ob.location = p
    d = t - p
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = ob
    return ob


def set_device(kind=None):
    """Render on a graphics card when there is one. kind: CPU, AUTO, OPTIX (NVIDIA RTX), CUDA (older NVIDIA),
    HIP (AMD), ONEAPI (Intel Arc) or METAL (Apple); default from the HOUSE_DEVICE environment variable, else CPU.
    A card that is asked for but not found falls back to the CPU with a message, so the same command works anywhere."""
    sc = bpy.context.scene
    kind = (kind or os.environ.get("HOUSE_DEVICE") or "CPU").upper()
    if kind == "CPU":
        sc.cycles.device = "CPU"
        return "CPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for k in (["OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"] if kind == "AUTO" else [kind]):
        try:
            prefs.compute_device_type = k
        except (TypeError, ValueError):
            continue
        (getattr(prefs, "refresh_devices", None) or prefs.get_devices)()
        cards = [d for d in prefs.devices if d.type == k]
        if cards:
            for d in prefs.devices:
                d.use = d.type == k
            sc.cycles.device = "GPU"
            return f"{k}: " + ", ".join(d.name for d in cards)
    print(f"no {kind} graphics card found: rendering on the CPU", flush=True)
    sc.cycles.device = "CPU"
    return "CPU"


def render_settings(res, samples, exposure, threads=0, wb=5000, look="AgX - Medium High Contrast", device=None):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    print("render device:", set_device(device), flush=True)
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.adaptive_min_samples = 0
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    try:
        cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        cy.denoising_prefilter = "ACCURATE"
    except Exception:
        pass
    cy.max_bounces = 12
    cy.diffuse_bounces = 5
    cy.glossy_bounces = 4
    cy.transmission_bounces = 8
    cy.transparent_max_bounces = 32
    cy.volume_bounces = 0
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.sample_clamp_direct = 0
    cy.sample_clamp_indirect = 6.0
    cy.blur_glossy = 1.0
    cy.use_light_tree = True
    try:
        cy.use_guiding = True
        cy.use_surface_guiding = True
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.threads_mode = "FIXED" if threads else "AUTO"
    if threads:
        sc.render.threads = threads
    sc.render.use_persistent_data = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = look
    sc.view_settings.exposure = exposure
    try:    # white balance near 5000 K: daylight reads neutral-warm, 2700-3000 K lights read amber (brief 3)
        sc.view_settings.use_white_balance = True
        sc.view_settings.white_balance_temperature = wb
    except Exception:
        pass
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "8"


def vignette(path, strength=0.22):
    try:
        import numpy as np
    except Exception:
        return
    img = bpy.data.images.load(str(path))
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / math.sqrt(2)
    f = 1 - strength * np.clip(r, 0, 1) ** 2.2
    px[..., :3] *= f[..., None]
    img.pixels[:] = px.ravel()
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


# ====================================================================================================== main
def build(args):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    plan = json.loads(Path(args.plan).read_text())
    assets = Path(args.assets)
    M = Mats(assets / "tex", args.extra)
    house = coll("house")
    C_struct = coll("structure", house)
    C_fix = coll("fixtures", house)
    C_style = coll("styling", house)
    C_env = coll("surroundings")
    C_light = coll("lights")
    C_assets = coll("asset sources")
    A = Assets([assets / "models", Path(args.extra) / "models" if args.extra else None], C_assets)
    lights = Lights(C_light)
    build_structure(plan, M, C_struct)
    build_fixtures(plan, M, C_fix, A)
    build_env(M, C_env, A)
    style_living(plan, M, C_style, A, lights)
    style_master(plan, M, C_style, A, lights)
    style_kitchen(plan, M, C_style, A, lights)
    style_exterior(plan, M, C_env, A, lights)
    vl = bpy.context.view_layer
    vl.layer_collection.children[C_assets.name].exclude = True
    print(f"  built in {time.time() - t0:.1f} s: {len(bpy.data.objects)} objects")
    return plan, M


def _load():
    """The machine's load average, for render_times.txt; Windows has none, so 0 there."""
    return os.getloadavg()[0] if hasattr(os, "getloadavg") else 0.0


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default=str(ROOT / "public/plan.json"))
    ap.add_argument("--assets", default=str(ROOT / "public/assets"))
    ap.add_argument("--extra", default=os.environ.get("HOUSE_EXTRA_ASSETS", ""))
    ap.add_argument("--shot", default="living", choices=list(SHOTS) + ["none", "top"])
    ap.add_argument("--res", default="960x540")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--out", default=".")
    ap.add_argument("--name", default="")
    ap.add_argument("--blend", default="")
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--exposure", type=float, default=None)
    ap.add_argument("--hour", type=float, default=None)
    ap.add_argument("--set", action="append", default=[], help="override a shot value, e.g. lens=20")
    ap.add_argument("--no-guiding", action="store_true")
    ap.add_argument("--exr", action="store_true", help="also save the scene-linear render as EXR")
    ap.add_argument("--threshold", type=float, default=0.02)
    ap.add_argument("--device", default=None,
                    help="CPU, AUTO, OPTIX (NVIDIA RTX), CUDA, HIP (AMD), ONEAPI, METAL; default $HOUSE_DEVICE or CPU")
    args = ap.parse_args(argv)
    shot = args.shot
    if shot != "none":
        for kv in args.set:
            k, v = kv.split("=", 1)
            SHOTS[shot][k] = json.loads(v)
        if args.hour is not None:
            SHOTS[shot]["hour"] = args.hour
    plan, M = build(args)
    if shot == "top":
        top_check(args)
        return
    if shot == "none":
        if args.blend:
            bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.blend).resolve()), compress=True)
        return
    s = SHOTS[shot]
    setup_world_and_sun(bpy.context.scene.collection, s["hour"], 30, s["sun"], s["sky"])
    camera(shot)
    res = tuple(int(v) for v in args.res.lower().split("x"))
    render_settings(res, args.samples, s["exposure"] if args.exposure is None else args.exposure, args.threads,
                    wb=s.get("wb", 5000), look=s.get("grade", "AgX - Medium High Contrast"), device=args.device)
    bpy.context.scene.cycles.adaptive_threshold = args.threshold
    if args.no_guiding:
        bpy.context.scene.cycles.use_guiding = False
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / (args.name or f"{shot}_{res[0]}x{res[1]}_{args.samples}spp.png")
    bpy.context.scene.render.filepath = str(path)
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.blend).resolve()), compress=True)
    load0 = _load()
    t = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t
    if args.exr:
        rr = bpy.data.images["Render Result"]
        ims = bpy.context.scene.render.image_settings
        ims.file_format = "OPEN_EXR"
        ims.color_depth = "16"
        rr.save_render(str(path.with_suffix(".exr")), scene=bpy.context.scene)
        ims.file_format = "PNG"
        ims.color_depth = "8"
    vignette(path)
    print(f"RENDERED {path} in {dt:.1f} s ({res[0]}x{res[1]}, {args.samples} spp max)")
    load1 = _load()
    with open(out / "render_times.txt", "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{path.name}\t{res[0]}x{res[1]}\t{args.samples} spp max"
                f"\tadaptive {bpy.context.scene.cycles.adaptive_threshold}\tguiding {bpy.context.scene.cycles.use_guiding}"
                f"\t{dt:.1f} s\tload {load0:.1f}->{load1:.1f}\n")


def top_check(args):
    """a plan view of the ground floor under the first-floor slab (Workbench): to check furniture placement"""
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("top")
    cd.type = "ORTHO"
    cd.ortho_scale = 34 * FT
    cd.clip_start = 0.01
    cd.clip_end = 20
    ob = bpy.data.objects.new("top", cd)
    sc.collection.objects.link(ob)
    ob.location = V(34.0, 10.8, 28.0)
    ob.rotation_euler = (0, 0, 0)     # image up = plan north (+x), image right = east (road)
    sc.camera = ob
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"
    sc.render.resolution_x, sc.render.resolution_y = 1200, 1200
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(out / "top_check.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", sc.render.filepath)


DESIGN_NOTES = """
On the drawings (ported exactly): walls, door and passage gaps, the window schedule's sizes, slabs and voids, stair,
railings, roof, parapet, stair room, wardrobes, seat steps, pool, steps, pebble court, indoor garden, planter.
Suggestions (not on the drawings): every finish, the fluted teak wall, the marble TV wall, false ceilings, coves, spots,
pendants, curtains, all furniture and decor, the car, trees, hedges, outdoor lights, footpaths.
"""

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    main(argv)
