"""Shared camera move for the format test: a lateral truck of the living-room camera.

72 frames at 24 fps (3 s). Offset along the camera's own X (right) axis goes from -0.20 m (frame 1) to
+0.1944 m (frame 72), linear (constant 13.3 cm/s, as a mid-move slice of a longer dolly). Frame 37 is
exactly the saved living.blend camera, so its stills compare directly with the 1080p proof still.
"""
FPS = 24
N = 72
HALF = 0.20          # metres
MID = 37             # frame that sits on the original camera


def offset(f):
    """lateral offset in metres for frame f (1-based)"""
    return -HALF + 2 * HALF * (f - 1) / N


def key_camera(cam, frames=range(1, N + 1)):
    """keyframe the camera location (linear) for every frame; returns the original matrix"""
    import bpy
    base = cam.matrix_basis.copy()     # (matrix_world is stale until the depsgraph updates)
    right = base.to_3x3().col[0].normalized()
    p0 = base.translation.copy()
    cam.animation_data_clear()
    for f in frames:
        cam.location = p0 + right * offset(f)
        cam.keyframe_insert("location", frame=f)
    act = cam.animation_data.action
    try:
        fcs = act.fcurves
    except AttributeError:   # layered actions (4.4+)
        fcs = [fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]
    for fc in fcs:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, N
    sc.render.fps = FPS
    return base, right
