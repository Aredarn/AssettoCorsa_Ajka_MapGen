"""bridge_render.py - Eevee 1280x720 views (BLEND, VIEWS json, OUTP prefix env vars) round the merged map's world origin"""
import bpy, json, math, os, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from pyproj import Transformer

ROOT = r"G:/SteamLibrary/steamapps/common/Blender/bakony_ac/"
SP = r"C:/Users/mesza/AppData/Local/Temp/claude/s/017650153638/scratchpad/"
OUT = SP + "x60_"
bpy.ops.wm.open_mainfile(filepath=ROOT + os.environ["BLEND"])
VIEWS = os.environ["VIEWS"]; OUTP = os.environ["OUTP"]
sc = bpy.context.scene
ll = np.array(json.load(open(ROOT + "cache_ajka/route.json")))[:, :2]
to_m = Transformer.from_crs(4326, 32633, always_xy=True)
X, Y = to_m.transform(ll[:, 0], ll[:, 1])
X, Y = np.asarray(X), np.asarray(Y)
ox, oy = 689700.0, 5220500.0      # the merged map's world origin (every region)
els = {}
for fn in ("loop_osm.json", "osm_area.json", "town_osm.json"):
    for e in json.load(open(ROOT + "cache_ajka/" + fn, encoding="utf-8"))["elements"]:
        els[(e["type"], e["id"])] = e
def way(i):
    e = els[("way", i)]
    g = [p for p in e["geometry"] if p]
    a, b = to_m.transform([p["lon"] for p in g], [p["lat"] for p in g])
    return np.c_[np.asarray(a) - ox, np.asarray(b) - oy]

# memory: only the faces within 400 m of a camera go into the BVH (the whole scene, ~20 M triangles as Python
# lists, ran the 16 GB PC out of RAM and froze it, 2026-12-04)
CAMS = []
for v in json.load(open(VIEWS)):
    a_, b_ = to_m.transform(v["lon"], v["lat"]); CAMS.append((a_ - ox, b_ - oy))
CAMS = np.array(CAMS); R_ = 400.0
Vs, Fs, fm, o = [], [], [], 0
for ob in bpy.data.objects:
    if ob.type == 'MESH' and (ob.name[:1].isdigit() or ob.name.startswith("TERRAIN")):
        bb = np.array([ob.matrix_world @ Vector(c) for c in ob.bound_box])
        lo_, hi_ = bb.min(0)[:2] - R_, bb.max(0)[:2] + R_
        if not ((CAMS >= lo_) & (CAMS <= hi_)).all(1).any():
            continue
        me = ob.data
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co)
        W_ = co.reshape(-1, 3) @ np.array(ob.matrix_world)[:3, :3].T + np.array(ob.matrix_world)[:3, 3]
        ms = [s.material.name if s.material else "-" for s in ob.material_slots] or ["-"]
        d2 = np.min(((W_[:, None, :2] - CAMS[None]) ** 2).sum(-1), axis=1) < R_ * R_
        keep = {}
        for p in me.polygons:
            if d2[p.vertices[0]]:
                Fs.append([keep.setdefault(i, len(keep)) + o for i in p.vertices])
                fm.append(ms[min(p.material_index, len(ms) - 1)])
        if keep:
            idx = np.fromiter(keep.keys(), np.int64, len(keep))
            Vs.append(W_[idx]); o += len(keep)
print("BVH faces near cameras:", len(Fs))
bvh = BVHTree.FromPolygons(np.vstack(Vs).tolist(), Fs)
def gz(px, py):
    h = bvh.ray_cast((px, py, 5000.0), (0, 0, -1))
    return (h[0].z, fm[h[2]]) if h[0] else (0.0, "none")

# ---- renders
w = bpy.data.worlds.new("sky"); sc.world = w; w.use_nodes = True
nt = w.node_tree; nt.nodes.clear()
sky = nt.nodes.new("ShaderNodeTexSky")
try:
    sky.sky_type = 'NISHITA'; sky.sun_elevation = math.radians(45); sky.sun_rotation = math.radians(160); sky.sun_disc = False
except Exception:
    pass
bg = nt.nodes.new("ShaderNodeBackground"); out_ = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(sky.outputs[0], bg.inputs[0]); nt.links.new(bg.outputs[0], out_.inputs[0])
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
sun.data.energy = 2.4; sun.data.angle = math.radians(0.8); sun.rotation_euler = (math.radians(40), 0, math.radians(200))
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.clip_end = 60000; cam.data.sensor_width = 36
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = -1.5
sc.render.engine = 'BLENDER_EEVEE'
for ob in bpy.data.objects:                      # (the collision-only trunks)
    if ob.type == 'MESH' and any(s.material and s.material.name == "tree_collision" for s in ob.material_slots):
        ob.hide_render = True


views = json.load(open(VIEWS))
cam.data.type = "PERSP"
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
for v in views:
    a_, b_ = to_m.transform(v["lon"], v["lat"]); px_, py_ = a_ - ox, b_ - oy
    z_ = gz(px_, py_)[0] + v.get("h", 2.4)
    cam.location = Vector((px_, py_, z_))
    cam.rotation_euler = (math.radians(90 + v.get("pitch", 0)), 0, -math.radians(v["heading"]))
    cam.data.lens = 18.0 / math.tan(math.radians(v.get("fov", 80) / 2))
    sc.render.filepath = OUTP + v["name"] + ".png"
    bpy.ops.render.render(write_still=True)
    print("shot", v["name"])
print("SV DONE")
