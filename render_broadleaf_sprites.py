"""
render_broadleaf_sprites.py - beech and oak sprites, generated with Sapling Tree Gen (Weber-Penn trees).

Run:  blender.exe -b --factory-startup --python bakony_ac/render_broadleaf_sprites.py [-- --only=beech_a --quick]

  * Sapling (GPL, extension "sapling_tree_gen", unpacked in vendor/) is loaded as a plain Python package and
    driven through its curve.tree_add operator. Nothing is installed into Blender; the add-on's
    user-preset folder lookup is answered with a throw-away folder.
  * Trees are generated at forest height, with our painted leaf textures (leaf_textures.py) on the leaf cards.
  * Each tree is baked to three side views (like the fir sprites): textures/sprites/<key>.png and an entry in
    sprites.json, and the raw renders land in sprites/_tmp for regrade_sprites.py.
"""
import os
import sys
import ast
import json
import math
import tempfile

import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "vendor"))
import render_tree_sprites as RS          # noqa: E402  (setup_scene, dilate_rgb, VIEWS, paths)
import leaf_textures                       # noqa: E402

_user = os.path.join(tempfile.gettempdir(), "sapling_user")
bpy.utils.extension_path_user = lambda package, path="", create=False: os.path.join(_user, path)
import sapling_tree_gen as SAP             # noqa: E402

PRESETS = os.path.join(HERE, "vendor", "sapling_tree_gen", "presets")

# key, sapling preset, overrides, target height (m), leaf texture, desired leaf length (m), bark colour
VARIANTS = [
    ("beech_a", "small_maple", {"seed": 11}, 24.0, "cluster_beech.png", 0.42, (0.26, 0.24, 0.22)),
    ("beech_b", "black_oak", {"seed": 5}, 26.0, "cluster_beech.png", 0.42, (0.24, 0.22, 0.20)),
    ("oak_a", "cambridge_oak", {"seed": 3}, 22.0, "cluster_oak.png", 0.46, (0.15, 0.12, 0.09)),
]


def load_preset(name):
    txt = open(os.path.join(PRESETS, name + ".py"), encoding="utf-8").read()
    body = "\n".join(l for l in txt.splitlines() if not l.strip().startswith("#"))
    return ast.literal_eval(body.strip())


def clear_all():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    # materials and node groups stay: Sapling caches and reuses them (deleting them left the trunk without a material)
    for coll in (bpy.data.meshes, bpy.data.curves):
        for b in list(coll):
            if b.users == 0:
                coll.remove(b)


def measure():
    """height, max horizontal radius from the trunk axis, zmin, first-leaf length"""
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    leaf_len = 0.1
    lv = bpy.data.objects.get("leaves")
    if lv is not None and len(lv.data.vertices):
        co = np.empty(len(lv.data.vertices) * 3, np.float32)
        lv.data.vertices.foreach_get("co", co)
        pts.append(co.reshape(-1, 3))
        poly = lv.data.polygons[0].vertices
        c = co.reshape(-1, 3)[list(poly)]
        leaf_len = float(max(np.linalg.norm(c[i] - c[(i + 1) % len(c)]) for i in range(len(c))))
    tr = bpy.data.objects.get("tree")
    if tr is not None:
        ev = tr.evaluated_get(dg)
        me = ev.to_mesh()
        if len(me.vertices):
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            pts.append(co.reshape(-1, 3))
        ev.to_mesh_clear()
    allp = np.vstack(pts)
    return float(allp[:, 2].max() - allp[:, 2].min()), float(np.hypot(allp[:, 0], allp[:, 1]).max()), \
        float(allp[:, 2].min()), leaf_len


def generate(preset, over, target_h, leaf_len_want):
    d = load_preset(preset)
    d.update(over)
    d["showLeaves"] = True
    d["leafShape"] = "rect"
    d["leafScaleX"] = 0.9                      # cards are leaf clusters, nearly as wide as long
    d["leafMaterial"] = True
    for it in range(3):
        clear_all()
        bpy.ops.curve.tree_add(**d)
        h, r, zmin, ll = measure()
        print("  gen %s try %d: height %.1f m, radius %.1f m, leaf %.3f m" % (preset, it, h, r, ll), flush=True)
        ok_h = abs(h - target_h) / target_h < 0.06
        ok_l = abs(ll - leaf_len_want) / leaf_len_want < 0.15
        if ok_h and ok_l:
            break
        if not ok_h:
            d["scale"] = float(d["scale"]) * target_h / h
        if not ok_l:
            d["leafScale"] = float(d["leafScale"]) * leaf_len_want / ll
    return h, r, zmin


def make_materials(leaf_png, bark_col):
    lv = bpy.data.objects["leaves"]
    mat = lv.data.materials[0]
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    trans = nt.nodes.new("ShaderNodeBsdfTranslucent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.35
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.join(HERE, "textures", leaf_png), check_existing=True)
    tex.interpolation = "Linear"
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "leafUV"
    nt.links.new(uvn.outputs["UV"], tex.inputs["Vector"])
    # tint variation across the crown: broad noise patches, slightly lighter toward the top
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.22
    noise.inputs["Detail"].default_value = 3.0
    nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.62, 0.74, 0.50, 1)
    ramp.color_ramp.elements[1].position = 0.65
    ramp.color_ramp.elements[1].color = (1.15, 1.08, 0.78, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    mixc = nt.nodes.new("ShaderNodeMix")
    mixc.data_type = "RGBA"
    mixc.blend_type = "MULTIPLY"
    mixc.inputs["Factor"].default_value = 0.85
    nt.links.new(tex.outputs["Color"], mixc.inputs[6])
    nt.links.new(ramp.outputs["Color"], mixc.inputs[7])
    nt.links.new(mixc.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(mixc.outputs[2], trans.inputs["Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.5
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(trans.outputs["BSDF"], mix.inputs[2])
    # transparency of the whole mix follows the leaf alpha
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    amix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tex.outputs["Alpha"], amix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], amix.inputs[1])
    nt.links.new(mix.outputs["Shader"], amix.inputs[2])
    nt.links.new(amix.outputs["Shader"], out.inputs["Surface"])
    # bark: our own material, bound explicitly to every material input of the tree's geometry nodes
    bark = bpy.data.materials.get("bark_sprite") or bpy.data.materials.new("bark_sprite")
    bark.use_nodes = True
    b = bark.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*bark_col, 1.0)
    b.inputs["Roughness"].default_value = 0.85
    tree = bpy.data.objects["tree"]
    bound = 0
    for mod in tree.modifiers:
        ng = getattr(mod, "node_group", None)
        if ng is None:
            continue
        for item in ng.interface.items_tree:
            if getattr(item, "item_type", "") == "SOCKET" and getattr(item, "in_out", "") == "INPUT" \
                    and getattr(item, "socket_type", "") == "NodeSocketMaterial":
                try:
                    getattr(mod.properties.inputs, item.identifier).value = bark       # Blender 5.2+
                except Exception:
                    mod[item.identifier] = bark
                bound += 1
        for n in ng.nodes:                                   # and any Set Material node left empty
            if n.bl_idname == "GeometryNodeSetMaterial" and not n.inputs["Material"].is_linked:
                n.inputs["Material"].default_value = bark
                bound += 1
    print("[broadleaf] bark material bound to %d inputs" % bound, flush=True)


def bake(key, preset, over, target_h, leaf_png, leaf_len, bark, meta, quick):
    from PIL import Image
    print("[broadleaf] %s from %s ..." % (key, preset), flush=True)
    h, r, zmin = generate(preset, over, target_h, leaf_len)
    make_materials(leaf_png, bark)
    sc = bpy.context.scene
    RS.setup_scene(sc)
    if quick:
        sc.cycles.samples = 12
    for o in bpy.data.objects:
        o.hide_render = o.name not in ("leaves", "tree")
    Hm, Wm = h * 1.02, 2 * r * 1.04
    big = max(Hm, Wm)
    maxside = 700 if quick else RS.MAXSIDE
    wpx, hpx = int(round(Wm / big * maxside)), int(round(Hm / big * maxside))
    sc.render.resolution_x, sc.render.resolution_y = wpx, hpx
    cz = zmin + h / 2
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
    tiles = []
    views = (0.0,) if quick else RS.VIEWS
    for az in views:
        a = math.radians(az)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        centre = Vector((0, 0, cz))
        cam.location = centre + d * 60.0
        cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
        sun.rotation_euler = (math.radians(52), 0, a + math.radians(40))
        p = os.path.join(RS.TMP, "%s_%d.png" % (key, int(az)))
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        tiles.append(RS.dilate_rgb(np.asarray(Image.open(p).convert("RGBA"))))
    if not quick:
        Image.fromarray(np.concatenate(tiles, axis=1)).save(os.path.join(RS.OUT, key + ".png"))
        meta[key] = {"height": Hm, "width": Wm, "zmin": zmin, "views": 3, "px_w": wpx, "px_h": hpx,
                     "source": "sapling:" + preset}
    print("[broadleaf] %s done: %.1f m tall, %.1f m wide, tile %dx%d" % (key, h, 2 * r, wpx, hpx), flush=True)


if __name__ == "__main__":
    os.makedirs(RS.TMP, exist_ok=True)
    leaf_textures.make_clusters()
    SAP.register()
    only = [a for a in sys.argv if a.startswith("--only=")]
    quick = "--quick" in sys.argv
    mp = os.path.join(RS.OUT, "sprites.json")
    meta = json.load(open(mp)) if os.path.exists(mp) else {}
    for key, preset, over, th, leaf_png, ll, bark in VARIANTS:
        if only and key not in only[0].split("=")[1].split(","):
            continue
        bake(key, preset, over, th, leaf_png, ll, bark, meta, quick)
        if not quick:
            json.dump(meta, open(mp, "w"), indent=1)
    print("[broadleaf] all done", flush=True)
