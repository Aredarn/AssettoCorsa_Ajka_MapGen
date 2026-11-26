"""
render_plant_sprites.py - bakes Poly Haven (CC0) forest-floor plants into clump sprites for the forest edge and
undergrowth along road 8301 (Street View 2024: ferns, nettles, young shrubs and long grass under the beeches).

Run:  blender.exe -b --factory-startup --python bakony_ac/render_plant_sprites.py

The scanned specimens are small, so every sprite is a clump: several copies of the species' variants, each
randomly rotated and scaled to a real roadside height, packed around one centre. Three orthographic views,
60 degrees apart, side by side in one atlas (same layout as render_tree_sprites.py):
    textures/sprites/<key>.png  +  entries in textures/sprites/sprites.json
"""
import os
import sys
import json
import math
import random

import bpy
import numpy as np
from mathutils import Vector, Euler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_tree_sprites as RT        # noqa: E402  (scene setup, halo-free dilation)

PH = RT.PH
OUT = RT.OUT
TMP = RT.TMP

# key -> (blend, object name filter, target height of one plant in m, plants in the clump, clump radius in m)
PLANTS = {
    "fern_a": ("fern_02/fern_02_2k.blend", lambda n: n.startswith("fern_02_"), 0.75, 7, 0.75),
    "nettle_a": ("nettle_plant/nettle_plant_2k.blend",
                 lambda n: n.endswith("_LOD0") and ("tall" in n or "medium" in n), 1.15, 11, 0.55),
    "bush_a": ("shrub_04/shrub_04_2k.blend", lambda n: n.endswith("_LOD0"), 1.7, 6, 0.65),
    "bush_b": ("shrub_03/shrub_03_2k.blend", lambda n: n.endswith("_LOD0"), 1.5, 7, 0.55),
    "tallgrass_a": ("grass_medium_02/grass_medium_02_2k.blend",
                    lambda n: n.startswith("grass_medium_02_") and len(n) == len("grass_medium_02_a"), 0.65, 9, 0.6),
}
MAXSIDE = 1024
SIMPLE_MAT = ("bush_a", "bush_b", "tallgrass_a")


def render_clump(key, blend, pick, h_target, n_plants, radius, meta):
    from PIL import Image
    bpy.ops.wm.open_mainfile(filepath=os.path.join(PH, blend))
    sc = bpy.context.scene
    RT.setup_scene(sc)
    src = [o for o in bpy.data.objects if o.type == "MESH" and pick(o.name)]
    if not src:
        raise RuntimeError("no objects for %s" % key)
    for o in bpy.data.objects:
        o.hide_render = True
        o.hide_viewport = True
    if key in SIMPLE_MAT:
        # these files use a translucency / mask leaf shader that blows out to near-white in this bake:
        # replace it with the plain scan colour + alpha mask
        aid = os.path.dirname(blend)
        tdir = os.path.join(PH, aid, "textures")
        for m in {mm for o in src for mm in o.data.materials if mm}:
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
            td = nt.nodes.new("ShaderNodeTexImage")
            td.image = bpy.data.images.load(os.path.join(tdir, "%s_diff_2k.jpg" % aid))
            ta = nt.nodes.new("ShaderNodeTexImage")
            ta.image = bpy.data.images.load(os.path.join(tdir, "%s_alpha_2k.png" % aid))
            ta.image.colorspace_settings.name = "Non-Color"
            uv = nt.nodes.new("ShaderNodeUVMap")
            nt.links.new(uv.outputs[0], td.inputs[0])
            nt.links.new(uv.outputs[0], ta.inputs[0])
            nt.links.new(td.outputs["Color"], bs.inputs["Base Color"])
            nt.links.new(ta.outputs["Color"], bs.inputs["Alpha"])
            bs.inputs["Roughness"].default_value = 0.8
            nt.links.new(bs.outputs[0], out.inputs[0])
            try:
                m.blend_method = "CLIP"
            except Exception:
                pass
    if key in SIMPLE_MAT:
        sc.view_settings.exposure = -1.6          # pale leaf scans: keep them out of clipping, graded later
    rng = random.Random(hash(key) & 0xFFFF)
    made = []
    for k in range(n_plants):
        s = src[k % len(src)]
        co = np.array([v.co[:] for v in s.data.vertices])
        sz = s.matrix_world.to_scale()
        h0 = float(co[:, 2].max() - co[:, 2].min()) * sz.z
        f = h_target / max(h0, 1e-4) * rng.uniform(0.7, 1.15)
        o = s.copy()                                       # shares the mesh and material
        sc.collection.objects.link(o)
        o.hide_render = False
        o.hide_viewport = False
        r = radius * math.sqrt(rng.random()) if k else 0.0
        a = rng.uniform(0, 2 * math.pi)
        o.location = Vector((r * math.cos(a), r * math.sin(a), -float(co[:, 2].min()) * sz.z * f))
        o.rotation_euler = Euler((0, 0, rng.uniform(0, 2 * math.pi)))
        o.scale = (sz.x * f, sz.y * f, sz.z * f)
        made.append(o)
    bpy.context.view_layer.update()
    pts = np.vstack([np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices]) for o in made])
    zmin, zmax = float(pts[:, 2].min()), float(pts[:, 2].max())
    rmax = float(np.hypot(pts[:, 0], pts[:, 1]).max())
    Hm = (zmax - zmin) * 1.03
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
    cam.data.clip_start, cam.data.clip_end = 0.05, 200
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sc.collection.objects.link(sun)
    sun.data.energy = 0.9
    sun.data.angle = math.radians(12)
    tiles = []
    for az in RT.VIEWS:
        a = math.radians(az)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        centre = Vector((0.0, 0.0, cz))
        cam.location = centre + d * 30.0
        cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
        sun.rotation_euler = (math.radians(52), 0, a + math.radians(40))
        p = os.path.join(TMP, "%s_%d.png" % (key, int(az)))
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        tiles.append(RT.dilate_rgb(np.asarray(Image.open(p).convert("RGBA"))))
    Image.fromarray(np.concatenate(tiles, axis=1)).save(os.path.join(OUT, key + ".png"))
    meta[key] = {"height": Hm, "width": Wm, "zmin": zmin - 0.04 * Hm, "views": len(RT.VIEWS), "px_w": wpx,
                 "px_h": hpx, "source": "clump of %d x %s" % (n_plants, os.path.basename(blend))}
    print("[plants] %s  %.2f m tall, %.2f m wide, %d plants" % (key, Hm, Wm, n_plants), flush=True)


if __name__ == "__main__":
    os.makedirs(TMP, exist_ok=True)
    mp = os.path.join(OUT, "sprites.json")
    meta = json.load(open(mp)) if os.path.exists(mp) else {}
    only = [a.split("=")[1].split(",") for a in sys.argv if a.startswith("--only=")]
    for key, (blend, pick, h, n, r) in PLANTS.items():
        if only and key not in only[0]:
            continue
        render_clump(key, blend, pick, h, n, r, meta)
        json.dump(meta, open(mp, "w"), indent=1)
    print("[plants] done", flush=True)
