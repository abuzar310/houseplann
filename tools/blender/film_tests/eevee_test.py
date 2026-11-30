"""A: EEVEE headless test on the living shot. usage: python -u eevee_test.py living.blend OUTDIR W H TAA FRAMES(comma)"""
import bpy, sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import move
blend, out, W, H, taa, frames = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
frames = [int(f) for f in frames.split(",")]
t0 = time.time()
import scene; scene.setup()
sc = bpy.context.scene
move.key_camera(sc.camera)
sc.render.engine = "BLENDER_EEVEE"
e = sc.eevee
e.taa_render_samples = taa
e.use_shadows = True
e.shadow_ray_count = 2
e.shadow_step_count = 8
e.use_raytracing = True
e.ray_tracing_method = "SCREEN"
e.ray_tracing_options.resolution_scale = "1"
e.ray_tracing_options.trace_max_roughness = 0.5
e.use_fast_gi = True
e.fast_gi_method = "GLOBAL_ILLUMINATION"
e.fast_gi_resolution = "2"
e.fast_gi_ray_count = 4
e.fast_gi_step_count = 8
e.fast_gi_distance = 0.0
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_depth = "8"
sc.render.film_transparent = False
try:
    import gpu
    print("GPU(pre):", gpu.platform.vendor_get(), "|", gpu.platform.renderer_get(), "|", gpu.platform.version_get(), flush=True)
except Exception as ex:
    print("gpu info (pre) failed:", ex, flush=True)
print(f"loaded+setup {time.time()-t0:.1f} s, load {os.getloadavg()[0]:.1f}", flush=True)
os.makedirs(out, exist_ok=True)
for f in frames:
    sc.frame_set(f)
    sc.render.filepath = os.path.join(out, f"e_{f:04d}.png")
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"FRAME {f} {time.time()-t:.1f} s  load {os.getloadavg()[0]:.1f}", flush=True)
    if f == frames[0]:
        try:
            import gpu
            print("GPU:", gpu.platform.vendor_get(), "|", gpu.platform.renderer_get(), "|", gpu.platform.version_get(), "|", gpu.platform.backend_type_get(), flush=True)
        except Exception as ex:
            print("gpu info failed", ex, flush=True)
print(f"TOTAL {time.time()-t0:.1f} s", flush=True)
