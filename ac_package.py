"""
ac_package.py - turns the built scene into an installable Assetto Corsa track:
    <name>.kn5 (written by kn5_writer, no KS Editor needed), ui images, and a zip that Content Manager accepts.

No Blender imports: build_track.py hands over plain numpy arrays.
"""
import os
import re
import json
import zipfile

import numpy as np
from PIL import Image, ImageDraw

import kn5_writer as K

# a second, invisible road surface UNDER_SKIN m below every road collision mesh: cars with a thin body collider
# (the driver's lexus_is200_tte: a 10 cm slab) went through the one-sided road surface at speed after a bump and
# fell under it (v79: road 8 after the VEDA gate, the 73115 straight, Csikolegelo). The lower skin faces up too,
# so a collider that got through the top one is pushed back up.
UNDER_SKIN = 0.18
# ksTree lighting: Kunos forests use ksAmbient 0.20-0.38 / ksDiffuse 0.18-0.22 (ks_highlands)
TREE_AMB, TREE_DIF = 0.30, 0.20


# Blender world (Z up) -> Assetto Corsa / FBX world (Y up): (x, y, z) -> (x, z, -y)
def to_ac(P):
    P = np.asarray(P, dtype=np.float64)
    return np.stack([P[..., 0], P[..., 2], -P[..., 1]], axis=-1)


# ------------------------------------------------------------------ materials
# blender material name -> (shader, diffuse file stem, normal file stem or None, props, alpha test)
def material_table(sprite_keys):
    t = {
        "road_asphalt": ("ksPerPixelNM", "road_diff", "road_nrm", K.NM_PROPS(0.30, 0.30, 0.10, 20.0), False),
        "terrain_grass": ("ksPerPixelNM", "grass_diff", "grass_nrm", K.NM_PROPS(0.26, 0.22, 0.02, 10.0), False),
        # forest floor in the shade of the crowns (the driver: "the sun shines too much into the deep woods")
        # v101: 0.15 / 0.11 looked black from the air and at the field edges (the driver's screenshot): as light as the
        # canopy material (the texture itself is ~60 % as bright as the grass; the crowns' shadows darken it further)
        "terrain_forest": ("ksPerPixelNM", "forest_diff", "forest_nrm", K.NM_PROPS(0.24, 0.18, 0.0, 10.0), False),
        "terrain_rock": ("ksPerPixelNM", "rock_diff", "rock_nrm", K.NM_PROPS(0.26, 0.22, 0.05, 20.0), False),
        "terrain_canopy": ("ksPerPixelNM", "canopy_diff", "canopy_nrm", K.NM_PROPS(0.24, 0.18, 0.0, 10.0), False),
        "tree_collision": ("ksPerPixel", "invisible", None, K.PERPIXEL_PROPS(0.5, 0.5), False),
    }
    for k in sprite_keys:
        t["tree_" + k] = ("ksTree", "sprites/" + k, None, K.TREE_PROPS(TREE_AMB, TREE_DIF, 0.30), True)
    return t


def _png_for(stem, tex_dir):
    return os.path.join(tex_dir, stem + ".png")


# v92: how far each kind of thing is drawn, metres (0 = always). Every mesh of three regions used to go to the graphics
# card whichever way the car looked: 12 800 meshes and 7 M triangles in an average view, most of them kilometres away and
# smaller than a pixel. The distance is where the thing is ~1 pixel at 1080p; the mesh's own radius is added.
SMALL = ("det_sg_", "det_sign", "det_delineator", "det_door", "det_iron", "det_pothole", "det_patch", "det_shop", "det_adboard",
         "det_priority", "det_chevron", "det_warn", "det_limit", "det_busstop", "det_fence_picket", "det_xing", "det_andrew", "det_fs",
         "det_mud", "det_mly")
MID = ("det_bld", "det_window", "det_wire", "det_fence", "det_paint", "det_kerb", "det_edge", "det_car", "det_lamp", "det_sig", "det_socle", "det_rail",
       "det_glass", "crop_", "det_paver", "det_gravel", "det_track", "det_rs")


def draw_distance(key, mat, V):
    if key == "PLANT":
        return 170.0
    if key == "TREEF":
        return 2200.0
    lo, hi = V.min(0), V.max(0)
    rad = 0.5 * float(np.linalg.norm(hi - lo))
    if key == "TREE":
        return 4500.0 + rad
    if key == "DETF" or not mat.startswith(("det_", "crop_")):     # towers, castles, terrain, the road: always
        return 0.0
    if mat.startswith(SMALL):
        return 900.0 + rad
    if mat.startswith(MID):
        return 1800.0 + rad
    return 5500.0 + rad                                             # walls, roofs, concrete, metal, streets


def write_kn5_file(path, root_name, records, dummies, tex_dir, cache_dir, sprite_keys, log=print, extra_mats=None):
    """records: dicts(name, V (Blender coords), F, UV (per vertex, Blender v), mats [names], face_mat or None)
    dummies: [(name, 4x4 row-vector matrix in AC space)]"""
    table = material_table(sprite_keys)
    if extra_mats:
        table.update(extra_mats)
    w = K.KN5Writer(root_name)
    used = []
    for rec in records:
        for m in rec["mats"]:
            if m not in used:
                used.append(m)
    if UNDER_SKIN and "tree_collision" not in used:
        used.append("tree_collision")                        # (the road under-skin's invisible material)
    for m in used:
        if m not in table:
            raise KeyError("no KN5 material definition for %r" % m)
        shader, dif, nrm, props, alpha = table[m]
        slots = []
        dtex = os.path.basename(dif) + ".dds"
        fmt = "DXT5" if alpha else "DXT1"
        w.add_texture(dtex, K.dds_cached(_png_for(dif, tex_dir), cache_dir, fmt))
        slots.append(("txDiffuse", dtex))
        if nrm:
            ntex = os.path.basename(nrm) + ".dds"
            w.add_texture(ntex, K.dds_cached(_png_for(nrm, tex_dir), cache_dir, "DXT5", flip_green=True))
            slots.append(("txNormal", ntex))
        w.add_material(m, shader, props, slots, alpha_test=alpha)
    log("kn5: %d materials, %d textures (%.0f MB as DDS)" % (len(w.materials), len(w.textures),
                                                           sum(len(v) for v in w.textures.values()) / 1e6))
    for name, rows in dummies:
        w.add_dummy(name, rows)
    counters = {}
    n_pieces = 0
    for rec in records:
        m = re.match(r"^\d*([A-Za-z]+)", rec["name"])
        key = m.group(1).upper() if m else "OBJ"
        V = to_ac(rec["V"])
        UV = np.asarray(rec["UV"], dtype=np.float64).copy()
        UV[:, 1] = 1.0 - UV[:, 1]
        F = np.asarray(rec["F"], dtype=np.int64)
        fm = rec.get("face_mat")
        if F.shape[1] == 4:                                   # quads (the road ribbon) -> two triangles each
            F = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
            fm = None if fm is None else np.concatenate([fm, fm])
        mats = rec["mats"]
        sprite = key in ("TREE", "TREEF", "PLANT")
        plant = key == "PLANT"
        far_tree = key == "TREEF"                         # trees away from the roads: no shadow, gone beyond 2.2 km
        for mi, mname in enumerate(mats):
            sel = np.where(fm == mi)[0] if fm is not None else np.arange(len(F))
            if len(sel) == 0:
                continue
            Fm = F[sel]
            phys = key in ("ROAD", "GRASS", "WALL", "SAND", "KERB")
            for part in (K.split_spatial(Fm, V) if phys else K.split_by_vertex_limit(Fm)):
                Fp = Fm[part]
                used_v, loc = np.unique(Fp, return_inverse=True)
                Fl = loc.reshape(-1, 3)
                Vp, UVp = V[used_v], UV[used_v]
                if sprite:
                    Np = np.tile(np.array([0.0, 1.0, 0.0]), (len(Vp), 1))
                    Tp = np.tile(np.array([1.0, 0.0, 0.0]), (len(Vp), 1))
                else:
                    Np, Tp = K.normals_tangents(Vp, Fl, UVp)
                if key in ("ROAD", "GRASS", "WALL", "SAND", "KERB"):
                    # collision meshes: two-digit running index + surface key (+ 3-digit suffix past 99), like Kunos
                    c = counters[key] = counters.get(key, 0) + 1
                    nm = "%02d%s" % (c % 100, key) + ("%03d" % (c // 100) if c >= 100 else "")
                else:
                    nm = "%s_%d" % (rec["name"], mi) if len(mats) > 1 else rec["name"]
                # only the invisible trunk colliders are hidden; house walls etc. are collision AND drawn
                # shadows: everything standing up casts them (as on Kunos tracks: trees, buildings, objects);
                # the ground, road surfaces and paint do not
                flat = key in ("ROAD", "GRASS", "TERRAIN", "SHOULDER", "SIDEWALK", "CURB", "SAND", "KERB") or                     mname in ("det_paint", "det_asphalt", "det_track", "tree_collision", "det_ballast", "det_ballast_old")
                # (ferns, nettles, shrubs and young trees: small chunks drawn within ~230 m only, no shadows - the
                # forest roads ran at 21 fps with every one of them drawn to the horizon)
                w.add_mesh(nm, Vp, Np, UVp, Tp, Fl, mname, cast_shadow=0 if (flat or plant or far_tree) else 1,
                           renderable=0 if mname == "tree_collision" else 1,
                           lod=(0.0, draw_distance(key, mname, Vp)))
                n_pieces += 1
                if key == "ROAD" and UNDER_SKIN:
                    c = counters[key] = counters.get(key, 0) + 1
                    nm2 = "%02d%s" % (c % 100, key) + ("%03d" % (c // 100) if c >= 100 else "")
                    Vd = Vp.copy()
                    Vd[:, 1] -= UNDER_SKIN
                    w.add_mesh(nm2, Vd, Np, UVp, Tp, Fl, "tree_collision", cast_shadow=0, renderable=0)
                    n_pieces += 1
        rec.clear()                                          # written: its arrays are no longer needed
    size = w.write(path)
    log("kn5: %s  %.0f MB | %d meshes, %d dummies, %.2f M vertices, %.2f M triangles" % (
        os.path.basename(path), size / 1e6, w.stats["meshes"], w.stats["dummies"], w.stats["verts"] / 1e6,
        w.stats["tris"] / 1e6))
    return w.stats


def write_layout_kn5(path, dummies, start_xyz, tex_dir, cache_dir):
    """a layout's own small kn5 (as Kunos does for the Nordschleife layouts): only the AC_START / AC_PIT / AC_TIME /
    AC_HOTLAP empties, plus one hidden marker triangle so the file has a material like every Kunos kn5"""
    w = K.KN5Writer("FBX: " + os.path.splitext(os.path.basename(path))[0] + ".fbx")
    w.add_texture("invisible.dds", K.dds_cached(os.path.join(tex_dir, "invisible.png"), cache_dir, "DXT5"))
    w.add_material("layout_marker", "ksPerPixel", K.PERPIXEL_PROPS(0.5, 0.5), [("txDiffuse", "invisible.dds")],
                   alpha_test=True)
    for name, rows in dummies:
        w.add_dummy(name, rows)
    c = to_ac(np.array([start_xyz]))[0] - np.array([0.0, 3.0, 0.0])        # 3 m under the road, never seen
    V = np.array([c, c + [0.1, 0, 0], c + [0, 0, 0.1]])
    w.add_mesh("LAYOUT_MARKER", V, np.tile([0.0, 1.0, 0.0], (3, 1)), np.zeros((3, 2)), np.tile([1.0, 0, 0], (3, 1)),
               np.array([[0, 2, 1]]), "layout_marker", renderable=0)
    return w.write(path)


# ------------------------------------------------------------------ ui images
def make_outline(path, x, y, size=512):
    """white centre-line drawing on transparent background (the track outline shown in menus)"""
    x = np.asarray(x); y = np.asarray(y)
    w, h = x.max() - x.min(), y.max() - y.min()
    s = (size - 24) / max(w, h)
    px = (x - x.min()) * s + 12
    py = (h - (y - y.min())) * s + 12            # north up
    img = Image.new("RGBA", (int(w * s) + 24, int(h * s) + 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = list(zip(px.tolist(), py.tolist()))
    d.line(pts + [pts[0]], fill=(255, 255, 255, 255), width=4, joint="curve")
    r = 7
    d.ellipse((pts[0][0] - r, pts[0][1] - r, pts[0][0] + r, pts[0][1] + r), fill=(255, 64, 40, 255))
    img.save(path)


def make_preview(path, source_png=None):
    """1920x1080 menu preview: a render of the track if there is one, a plain gradient otherwise"""
    if source_png and os.path.exists(source_png):
        im = Image.open(source_png).convert("RGB")
        tw, th = 1920, 1080
        sc = max(tw / im.width, th / im.height)
        im = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
        l, t = (im.width - tw) // 2, (im.height - th) // 2
        im.crop((l, t, l + tw, t + th)).save(path)
    else:
        a = np.linspace(0, 1, 1080)[:, None, None]
        arr = (np.array([120, 160, 210]) * (1 - a) + np.array([70, 100, 50]) * a) * np.ones((1, 1920, 1))
        Image.fromarray(arr.astype(np.uint8)).save(path)


# ------------------------------------------------------------------ zip for Content Manager
def make_zip(zip_path, ac_dir, track_id):
    """<track_id>/ at the root of the archive, as Content Manager expects for a track. Everything in the track folder
    except the FBX export and its loose texture copies (all kn5s, models*.ini, layout folders, ui, extension)"""
    keep = []
    for root, dirs, files in os.walk(ac_dir):
        rel_root = os.path.relpath(root, ac_dir)
        if rel_root.split(os.sep)[0] == "texture":
            continue
        for fn in files:
            if fn.lower().endswith((".fbx", ".fbx.bak")):
                continue
            keep.append(os.path.relpath(os.path.join(root, fn), ac_dir).replace("\\", "/"))
    if os.path.exists(zip_path):
        os.remove(zip_path)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        for rel in keep:
            src = os.path.join(ac_dir, rel)
            if os.path.exists(src):
                z.write(src, "%s/%s" % (track_id, rel))
    return os.path.getsize(zip_path), keep
