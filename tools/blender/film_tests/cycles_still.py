"""C: one quality Cycles still of the living truck at frame F, with horizontal overscan and a depth pass.
usage: python -u cycles_still.py OUTDIR FRAME W H PAD SAMPLES [THRESHOLD] [--depth-only]
Renders (W+2*PAD) x H with the same focal length and framing as the W x H shot (sensor widened, lens shift rescaled),
so the centre W x H crop is the shot. Writes still_fNNNN.png (16-bit, display-referred: AgX look/exposure/WB of the
shot, no vignette), still_fNNNN_depth.npy (float32 planar depth, metres) and still_fNNNN.json (camera numbers).
Quality settings are the proof still's (adaptive 0.02, path guiding, OIDN albedo+normal, full bounces).
"""
import bpy, sys, time, os, resource, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import move, scene

out, F, W, H, PAD, SPP = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
DEPTH_ONLY = "--depth-only" in sys.argv
if DEPTH_ONLY:
    sys.argv.remove("--depth-only")
THR = float(sys.argv[7]) if len(sys.argv) > 7 else 0.02
os.makedirs(out, exist_ok=True)
sc, cam = scene.setup(res=(W, H), samples=SPP)
move.key_camera(cam)
sc.frame_set(F)
cd = cam.data
WO = W + 2 * PAD
cd.sensor_fit = "HORIZONTAL"
cd.sensor_width = 36.0 * WO / W
cd.shift_y = cd.shift_y * W / WO
sc.render.resolution_x, sc.render.resolution_y = WO, H
sc.cycles.adaptive_threshold = THR
vl = bpy.context.view_layer
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_depth = "16"
tag = f"still_f{F:04d}"
sc.render.filepath = os.path.join(out, tag + ".png")
dt = cpu = 0.0
if not DEPTH_ONLY:
  t = time.time()
  ru = resource.getrusage(resource.RUSAGE_SELF)
  c0 = ru.ru_utime + ru.ru_stime
  print(f"render {WO}x{H} spp {SPP} thr {THR} frame {F} offset {move.offset(F):+.4f} m; load {os.getloadavg()[0]:.1f}", flush=True)
  bpy.ops.render.render(write_still=True)
  dt = time.time() - t
  ru = resource.getrusage(resource.RUSAGE_SELF)
  cpu = ru.ru_utime + ru.ru_stime - c0
  print(f"STILL {tag} {dt:.1f} s  cpu {cpu:.0f} s (= {cpu / os.cpu_count():.1f} s on {os.cpu_count()} free cores); load {os.getloadavg()[0]:.1f}", flush=True)
# depth: a separate 1-sample render with a centred pixel filter (no antialiasing, so every depth value belongs to
# one surface), no bounces, no denoising; transparent surfaces under the view layer's alpha threshold (glass, sheers)
# are skipped by the Z pass, as in the beauty render.
cy = sc.cycles
cy.samples = 1
cy.use_adaptive_sampling = False
cy.use_denoising = False
cy.use_guiding = False
cy.max_bounces = cy.diffuse_bounces = cy.glossy_bounces = cy.transmission_bounces = 0
sc.render.filter_size = 0.01
vl.use_pass_z = True
# A 1-sample Z pass picks randomly between a part-transparent surface and what is behind it (speckled depth on the
# sheers and the glass). Make the choice deterministic for the depth render only: window glass fully see-through
# (depth = the garden behind it), sheer curtains opaque (depth = the curtain; what shows through them moves with it).
for m in bpy.data.materials:
    if m.name in ("glass", "sheer voile") and m.node_tree:
        nt = m.node_tree
        outn = [n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"]
        if not outn:
            continue
        bsdf = nt.nodes.new("ShaderNodeBsdfTransparent" if m.name == "glass" else "ShaderNodeBsdfDiffuse")
        for o in outn:
            nt.links.new(bsdf.outputs[0], o.inputs["Surface"])
        print("depth override:", m.name, "->", bsdf.bl_idname, flush=True)
t = time.time()
ru = resource.getrusage(resource.RUSAGE_SELF)
c0 = ru.ru_utime + ru.ru_stime
bpy.ops.render.render(write_still=False)
dtz = time.time() - t
ru = resource.getrusage(resource.RUSAGE_SELF)
cpuz = ru.ru_utime + ru.ru_stime - c0
print(f"DEPTH render {dtz:.1f} s  cpu {cpuz:.0f} s", flush=True)
rr = bpy.data.images["Render Result"]
ims = sc.render.image_settings
try:
    ims.media_type = "MULTI_LAYER_IMAGE"      # Blender 5.x
except Exception:
    pass
try:
    ims.file_format = "OPEN_EXR"
except Exception:
    ims.file_format = "OPEN_EXR_MULTILAYER"   # Blender 4.x
ims.color_depth = "32"
exr = os.path.join(out, tag + ".exr")
rr.save_render(exr, scene=sc)
import OpenEXR
z = None
with OpenEXR.File(exr, separate_channels=True) as f:     # Blender 5 writes one part per pass
    for part in f.parts:
        for k, c in part.channels.items():
            if k.endswith("Depth.Z") or k == "Z":
                z = np.array(c.pixels, dtype=np.float32)
                print("EXR depth channel", part.name(), k, z.shape, flush=True)
assert z is not None, "no depth channel in " + exr
np.save(os.path.join(out, tag + "_depth.npy"), z)
os.remove(exr)
# check the depth convention against scene.ray_cast at a few pixels (planar z vs. ray length)
dg = bpy.context.evaluated_depsgraph_get()
mw = cam.matrix_world
tr, br, bl, tl = cd.view_frame(scene=sc)
checks = []
for (px, py) in [(WO * 0.5, H * 0.9), (WO * 0.2, H * 0.8), (WO * 0.85, H * 0.6), (WO * 0.45, H * 0.3), (WO * 0.7, H * 0.85)]:
    u, v = (px + 0.5) / WO, (py + 0.5) / H
    p = tl.lerp(tr, u).lerp(bl.lerp(br, u), v)
    d = (mw.to_3x3() @ p).normalized()
    hit, loc, nor, idx, ob, _ = sc.ray_cast(dg, mw.translation, d)
    if not hit:
        continue
    planar = (mw.inverted() @ loc).z * -1
    dist = (loc - mw.translation).length
    zz = float(z[int(py), int(px)])
    checks.append(dict(px=px, py=py, obj=ob.name, zpass=zz, planar=planar, dist=dist))
    print(f"  depth check ({px:.0f},{py:.0f}) {ob.name}: Z pass {zz:.3f}  planar {planar:.3f}  ray {dist:.3f}", flush=True)
fpx = cd.lens / cd.sensor_width * WO
jpath = os.path.join(out, tag + ".json")
if DEPTH_ONLY and os.path.exists(jpath):        # keep the beauty render's timing from an earlier run
    old = json.load(open(jpath))
    dt, cpu = old.get("render_s", dt), old.get("cpu_s", cpu)
json.dump(dict(frame=F, offset=move.offset(F), W=W, H=H, pad=PAD, WO=WO, f_px=fpx, render_s=dt, cpu_s=cpu, depth_s=dtz, depth_cpu_s=cpuz, spp=SPP, thr=THR,
               shift_y=cd.shift_y, sensor_width=cd.sensor_width, checks=checks),
          open(os.path.join(out, tag + ".json"), "w"), indent=1)
print(f"f_px {fpx:.2f}", flush=True)
