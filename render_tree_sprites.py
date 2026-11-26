"""
render_tree_sprites.py - bakes Poly Haven (CC0) tree models into transparent billboard sprites.

Run:  blender.exe -b --factory-startup --python bakony_ac/render_tree_sprites.py

For every tree it renders three orthographic side views, 60 degrees apart, one per plane of a
three-plane cross billboard, and packs them side by side into one RGBA atlas:
    textures/sprites/<key>.png   +   textures/sprites/sprites.json  (size and layout of every sprite)
Lighting is mostly ambient with a soft key light, so the baked sprite does not fight the game's sun.
"""
import os
import sys
import json
import math

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "textures", "sprites")
TMP = os.path.join(OUT, "_tmp")
PH = os.path.join(HERE, "assets", "polyhaven")

# (key, blend file, object to render, render samples)
SPECS = [
    ("fir_a", "fir_tree_01/fir_tree_01_1k.blend", "fir_tree_01_a_LOD2"),
    ("fir_b", "fir_tree_01/fir_tree_01_1k.blend", "fir_tree_01_b_LOD2"),
    ("fir_c", "fir_tree_01/fir_tree_01_1k.blend", "fir_tree_01_c_LOD2"),
    ("broad_a", "tree_small_02/tree_small_02_1k.blend", "tree_small_02_LOD1"),
]
VIEWS = (0.0, 60.0, 120.0)        # azimuth of the camera, degrees
MAXSIDE = 1536                    # px of the longer side of one view
SAMPLES = 48


def setup_scene(sc):
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.resolution_percentage = 100
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.82, 0.88, 1.0, 1.0)
    bg.inputs["Strength"].default_value = 1.15


def dilate_rgb(rgba, passes=4):
    """spread opaque colours into transparent texels so mip-mapping never shows dark halos"""
    from PIL import Image, ImageFilter
    a = rgba[..., 3:4].astype(np.float32) / 255.0
    rgb = rgba[..., :3].astype(np.float32)
    out = rgb.copy()
    cov = (a > 0.02).astype(np.float32)
    cur = rgb * cov
    curc = cov
    for _ in range(passes):
        im = Image.fromarray(np.clip(cur, 0, 255).astype(np.uint8))
        imc = Image.fromarray((curc[..., 0] * 255).astype(np.uint8))
        b = np.asarray(im.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32)
        bc = np.asarray(imc.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32)[..., None] / 255.0
        fill = b / np.maximum(bc, 1e-3)
        newcov = (bc > 0.01).astype(np.float32)
        cur = np.where(curc > 0, cur, fill * newcov)
        curc = np.maximum(curc, newcov)
    out = np.where(cov > 0, rgb, cur)
    res = np.concatenate([out, rgba[..., 3:4].astype(np.float32)], axis=-1)
    return np.clip(res, 0, 255).astype(np.uint8)


def render_one(key, blend, objname, meta):
    from PIL import Image
    bpy.ops.wm.open_mainfile(filepath=os.path.join(PH, blend))
    sc = bpy.context.scene
    setup_scene(sc)
    target = bpy.data.objects[objname]
    for o in bpy.data.objects:
        o.hide_render = (o is not target)
        o.hide_viewport = (o is not target)
    # the tree's own bounds in world space
    mw = target.matrix_world
    co = np.array([(mw @ v.co)[:] for v in target.data.vertices])
    # the variants sit side by side in the file: measure and aim from this tree's own trunk axis
    tx0, ty0 = float(mw.translation.x), float(mw.translation.y)
    co[:, 0] -= tx0
    co[:, 1] -= ty0
    zmin, zmax = float(co[:, 2].min()), float(co[:, 2].max())
    rmax = float(np.hypot(co[:, 0], co[:, 1]).max())
    Hm = (zmax - zmin) * 1.02
    Wm = 2 * rmax * 1.04
    big = max(Hm, Wm)
    wpx = int(round(Wm / big * MAXSIDE))
    hpx = int(round(Hm / big * MAXSIDE))
    sc.render.resolution_x, sc.render.resolution_y = wpx, hpx
    cz = (zmin + zmax) / 2

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = big
    cam.data.sensor_fit = "AUTO"
    cam.data.clip_start, cam.data.clip_end = 0.1, 500

    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sc.collection.objects.link(sun)
    sun.data.energy = 0.9
    sun.data.angle = math.radians(12)
    sun.rotation_euler = (math.radians(50), 0, math.radians(35))

    tiles = []
    for az in VIEWS:
        a = math.radians(az)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        centre = Vector((tx0, ty0, cz))
        cam.location = centre + d * 60.0
        cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
        sun.rotation_euler = (math.radians(52), 0, a + math.radians(40))   # key light from upper left of every view
        p = os.path.join(TMP, "%s_%d.png" % (key, int(az)))
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        im = np.asarray(Image.open(p).convert("RGBA"))
        tiles.append(dilate_rgb(im))
    atlas = np.concatenate(tiles, axis=1)
    Image.fromarray(atlas).save(os.path.join(OUT, key + ".png"))
    meta[key] = {"height": Hm, "width": Wm, "zmin": zmin, "views": len(VIEWS), "px_w": wpx, "px_h": hpx,
                 "source": objname}
    print("[sprites] %s  tree %.1f m tall, %.1f m wide, tile %dx%d px" % (key, zmax - zmin, 2 * rmax, wpx, hpx),
          flush=True)


if __name__ == "__main__":
    os.makedirs(TMP, exist_ok=True)
    only = [a for a in sys.argv if a.startswith("--only=")]
    meta = {}
    mp = os.path.join(OUT, "sprites.json")
    if os.path.exists(mp):
        meta = json.load(open(mp))
    for key, blend, obj in SPECS:
        if only and key not in only[0].split("=")[1].split(","):
            continue
        render_one(key, blend, obj, meta)
        json.dump(meta, open(mp, "w"), indent=1)
    print("[sprites] done", flush=True)
