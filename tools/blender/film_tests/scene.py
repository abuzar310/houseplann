"""Build the living-room shot in-process from the house repo's build_scene.py (same steps as its main(), no render):
geometry, styling, sun + sky, the 'living' camera, Cycles settings, AgX look/exposure/white balance of the shot."""
import os, sys, time, types
HOUSE = os.environ.get("HOUSE_REPO", os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../..")))
EXTRA = os.environ.get("HOUSE_EXTRA_ASSETS", os.path.join(HOUSE, ".cache", "blender-assets"))
# the scene builder is pinned (house repo commit c483216, tools/blender/build_scene.py + public/plan.json) so that the
# repo changing under a long test cannot change the scene between methods; textures/models still come from the repo.
PINNED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pinned")
sys.path.insert(0, PINNED if os.path.exists(os.path.join(PINNED, "build_scene.py")) else os.path.join(HOUSE, "tools/blender"))


def setup(shot="living", res=(1280, 720), samples=32):
    _argv = sys.argv
    sys.argv = ["x"]
    import bpy
    import build_scene as bs
    sys.argv = _argv
    t = time.time()
    plan = os.path.join(PINNED, "plan.json") if os.path.exists(os.path.join(PINNED, "plan.json")) else os.path.join(HOUSE, "public/plan.json")
    args = types.SimpleNamespace(plan=plan, assets=os.path.join(HOUSE, "public/assets"), extra=EXTRA)
    print("SCENE builder", bs.__file__, "plan", plan, flush=True)
    bs.build(args)
    s = bs.SHOTS[shot]
    bs.setup_world_and_sun(bpy.context.scene.collection, s["hour"], 30, s["sun"], s["sky"])
    cam = bs.camera(shot)
    bs.render_settings(res, samples, s["exposure"], 0, wb=s.get("wb", 5000), look=s.get("grade", "AgX - Medium High Contrast"))
    print(f"SCENE built in {time.time() - t:.1f} s", flush=True)
    return bpy.context.scene, cam
