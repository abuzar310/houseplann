"""B: cheap Cycles animation of the living truck.
usage: python -u cycles_anim.py living.blend OUTDIR W H SAMPLES FRAMES [--seed animated|fixed|N] [--prefix b] [--threshold 0.05]
FRAMES: "1-72", "1,2,37" or "37x2" (same frame twice, seeds 0 and 1: for the noise-flicker measurement)
"""
import bpy, sys, time, os, resource, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import move

ap = argparse.ArgumentParser()
ap.add_argument("blend"); ap.add_argument("out"); ap.add_argument("W", type=int); ap.add_argument("H", type=int)
ap.add_argument("samples", type=int); ap.add_argument("frames")
ap.add_argument("--seed", default="animated"); ap.add_argument("--prefix", default="b")
ap.add_argument("--threshold", type=float, default=0.0)
ap.add_argument("--bounces", default="cheap")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])

if "x" in a.frames:
    f, n = a.frames.split("x"); jobs = [(int(f), s) for s in range(int(n))]
elif "-" in a.frames:
    f0, f1 = a.frames.split("-"); jobs = [(f, None) for f in range(int(f0), int(f1) + 1)]
else:
    jobs = [(int(f), None) for f in a.frames.split(",")]

t0 = time.time()
import scene; scene.setup()
sc = bpy.context.scene
move.key_camera(sc.camera)
cy = sc.cycles
# device: set by scene.setup() through build_scene.set_device ($HOUSE_DEVICE, default CPU)
cy.samples = a.samples
cy.use_adaptive_sampling = a.threshold > 0
if a.threshold > 0:
    cy.adaptive_threshold = a.threshold
    cy.adaptive_min_samples = 0
cy.use_denoising = True
cy.denoiser = "OPENIMAGEDENOISE"
cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
cy.denoising_prefilter = "ACCURATE"
try:
    cy.denoising_quality = "HIGH"
except Exception:
    pass
cy.use_guiding = False
if a.bounces == "cheap":
    cy.max_bounces = 6
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 2
    cy.transmission_bounces = 6
    cy.transparent_max_bounces = 12
cy.caustics_reflective = False
cy.caustics_refractive = False
cy.sample_clamp_indirect = 3.0
cy.use_light_tree = True
if a.seed == "animated":
    cy.use_animated_seed = True
else:
    cy.use_animated_seed = False
    cy.seed = 0 if a.seed == "fixed" else int(a.seed)
sc.render.use_persistent_data = True
sc.render.resolution_x, sc.render.resolution_y = a.W, a.H
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_depth = "8"
os.makedirs(a.out, exist_ok=True)
print(f"setup {time.time()-t0:.1f} s; spp {a.samples} thr {a.threshold} seed {a.seed} bounces {a.bounces}; "
      f"load {os.getloadavg()[0]:.1f}", flush=True)
times = []
for i, (f, s) in enumerate(jobs):
    sc.frame_set(f)
    if s is not None:
        cy.use_animated_seed = False
        cy.seed = s
        name = f"{a.prefix}_{f:04d}_s{s}.png"
    else:
        name = f"{a.prefix}_{f:04d}.png"
    sc.render.filepath = os.path.join(a.out, name)
    t = time.time()
    ru = resource.getrusage(resource.RUSAGE_SELF)
    c0 = ru.ru_utime + ru.ru_stime
    bpy.ops.render.render(write_still=True)
    ru = resource.getrusage(resource.RUSAGE_SELF)
    cpu = ru.ru_utime + ru.ru_stime - c0
    dt = time.time() - t
    times.append(dt)
    print(f"FRAME {f} {name} {dt:.1f} s  cpu {cpu:.0f} s (= {cpu / os.cpu_count():.1f} s on {os.cpu_count()} free cores)  load {os.getloadavg()[0]:.1f}", flush=True)
rest = times[1:] or times
print(f"TOTAL {time.time()-t0:.1f} s; first {times[0]:.1f} s; rest mean {sum(rest)/len(rest):.1f} s over {len(rest)}", flush=True)
