"""
merge_regions.py - one Assetto Corsa track folder from several separately built regions of the merged map
(Ajka + Bakony + the county tiles). Every region is built round the same world origin and elevation base
(trackcfg "world_origin" / "world_base"), so its scenery kn5 sits at POSITION=0 beside the others.

  python merge_regions.py <out folder name> <region ac_track dir> [<region ac_track dir> ...]
  e.g. python merge_regions.py veszprem_megye out_ajka/ac_track out_bakony2/ac_track
       -> out_merged/<name>/   (big files hard-linked from the region folders, so no extra disk space)

Per region: its scenery kn5s (every *.kn5 not starting with "layout_") are loaded by EVERY layout; its layouts
(layouts.json) keep their folders (ai, data, map.png), layout_<L>.kn5 and ui/<L>; a layout name that two regions
share gets the region's prefix. The first region's root files (extension/, texture/, README) are the merged
folder's; later regions' ext_config.ini sections are appended (CSP reads them all).
"""
import os
import sys
import json
import shutil
import math
import struct

HERE = os.path.dirname(os.path.abspath(__file__))


def link(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        os.remove(dst)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def link_tree(src, dst):
    for r, _, fs in os.walk(src):
        for f in fs:
            link(os.path.join(r, f), os.path.join(dst, os.path.relpath(os.path.join(r, f), src)))


def copy_tree(src, dst):            # small text files that get edited: real copies, never links
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def models(entries):
    out = []
    for i, fn in enumerate(entries):
        out += ["[MODEL_%d]" % i, "FILE=%s" % fn, "POSITION=0,0,0", "ROTATION=0,0,0", ""]
    return "\r\n".join(out)


def read_map(layout_dir):
    """(RGBA image, scale, x_offset, z_offset) of a layout's map.png + data/map.ini (pixel = (x + off) / scale)"""
    from PIL import Image
    ini = {}
    for ln in open(os.path.join(layout_dir, "data", "map.ini"), encoding="utf-8"):
        if "=" in ln:
            k, v = ln.strip().split("=", 1)
            ini[k] = float(v)
    return Image.open(os.path.join(layout_dir, "map.png")).convert("RGBA"), ini["SCALE_FACTOR"], ini["X_OFFSET"], ini["Z_OFFSET"]


def ai_start(layout_dir):
    """AC (x, z) of the first point of the layout's AI line (the start)"""
    p = os.path.join(layout_dir, "ai", "fast_lane.ai")
    with open(p, "rb") as f:
        hdr = f.read(16 + 20)
    x, y, z = struct.unpack("<3f", hdr[16:28])
    return x, z


def merged_maps(out, lays, max_px=3000):
    """one map over every region for each layout: the in-game minimap (map.png + data/map.ini), the menu outline
    (all roads, red dot = this layout's start) and the menu preview (the map round the start). The regions' own
    images only showed their own part (and the preview was a plain gradient)."""
    from PIL import Image, ImageDraw
    base = {}                                   # region dir -> its first layout's map (no touge highlight)
    for L2, L, rd in lays:
        base.setdefault(rd, read_map(os.path.join(out, L2)))
    ext = []
    for im, s, xo, zo in base.values():
        ext.append((-xo, -zo, im.width * s - xo, im.height * s - zo))
    x0, z0 = min(e[0] for e in ext), min(e[1] for e in ext)
    x1, z1 = max(e[2] for e in ext), max(e[3] for e in ext)
    S = max(x1 - x0, z1 - z0) / max_px
    W, H = int(math.ceil((x1 - x0) / S)), int(math.ceil((z1 - z0) / S))

    def paste(canvas, m):
        im, s, xo, zo = m
        w, h = max(1, int(round(im.width * s / S))), max(1, int(round(im.height * s / S)))
        canvas.alpha_composite(im.resize((w, h), Image.LANCZOS), (int(round((-xo - x0) / S)), int(round((-zo - z0) / S))))
    for L2, L, rd in lays:
        ld = os.path.join(out, L2)
        own = read_map(ld)
        cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for r2, m in base.items():
            if r2 != rd:
                paste(cv, m)
        paste(cv, own)
        for p in (os.path.join(ld, "map.png"), os.path.join(ld, "data", "map.ini")):
            os.remove(p)                        # hard links into the region build: never write through them
        cv.save(os.path.join(ld, "map.png"))
        with open(os.path.join(ld, "data", "map.ini"), "w", encoding="utf-8", newline="\r\n") as f:
            f.write("[PARAMETERS]\nWIDTH=%.2f\nHEIGHT=%.2f\nMARGIN=20\nSCALE_FACTOR=%.6f\nMAX_SIZE=%d\nX_OFFSET=%.3f\n"
                    "Z_OFFSET=%.3f\nDRAWING_SIZE=10\n" % (W, H, S, max_px, -x0, -z0))
        sx, sz = ai_start(ld)
        cx, cy = (sx - x0) / S, (sz - z0) / S
        ud = os.path.join(out, "ui", L2)
        os.makedirs(ud, exist_ok=True)
        # outline: every road, white on transparent, red dot at the start
        k = 500.0 / max(W, H)
        ol = cv.resize((max(1, int(W * k)), max(1, int(H * k))), Image.LANCZOS)
        a = ol.split()[3].point(lambda v: min(255, int(v * 2.2)))
        ol = Image.merge("RGBA", (a.point(lambda v: 255),) * 3 + (a,))
        ol2 = Image.new("RGBA", (ol.width + 24, ol.height + 24), (0, 0, 0, 0))
        ol2.alpha_composite(ol, (12, 12))
        d = ImageDraw.Draw(ol2)
        px, py = cx * k + 12, cy * k + 12
        d.ellipse((px - 8, py - 8, px + 8, py + 8), fill=(255, 64, 40, 255), outline=(255, 255, 255, 255), width=2)
        ol2.save(os.path.join(ud, "outline.png"))
        # preview: 1920x1080, the map 30 km wide round the start on a dark green ground
        span = 30000.0 / S                       # canvas px across the preview
        hh = span * 1080 / 1920
        crop = cv.crop((int(cx - span / 2), int(cy - hh / 2), int(cx + span / 2), int(cy + hh / 2))).resize((1920, 1080), Image.LANCZOS)
        pv = Image.new("RGBA", (1920, 1080), (28, 44, 30, 255))
        pv.alpha_composite(crop)
        d = ImageDraw.Draw(pv)
        d.ellipse((960 - 22, 540 - 22, 960 + 22, 540 + 22), outline=(255, 64, 40, 255), width=6)
        d.ellipse((960 - 9, 540 - 9, 960 + 9, 540 + 9), fill=(255, 64, 40, 255))
        pv.convert("RGB").save(os.path.join(ud, "preview.png"))
    print("maps: one %dx%d map over %d region(s), %.1f m/px, outline + preview per layout" % (W, H, len(base), S))


def main(name, regions):
    out = os.path.join(HERE, "out_merged", name)
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    scen, lays, seen = [], [], set()
    for k, rd in enumerate(regions):
        rd = os.path.join(HERE, rd)
        tag = os.path.basename(os.path.dirname(rd.rstrip("/\\"))).replace("out_", "") or "r%d" % k
        for f in sorted(os.listdir(rd)):
            if f.endswith(".kn5") and not f.startswith("layout_"):
                link(os.path.join(rd, f), os.path.join(out, f))
                scen.append(f)
        for L in json.load(open(os.path.join(rd, "layouts.json"), encoding="utf-8")):
            L2 = L if L not in seen else "%s_%s" % (tag, L)
            seen.add(L2)
            lays.append((L2, L, rd))
        if k == 0:
            for f in os.listdir(rd):
                p = os.path.join(rd, f)
                if os.path.isfile(p) and f.endswith(".txt"):
                    link(p, os.path.join(out, f))
            if os.path.isdir(os.path.join(rd, "extension")):
                copy_tree(os.path.join(rd, "extension"), os.path.join(out, "extension"))
        else:
            ext = os.path.join(rd, "extension", "ext_config.ini")
            if os.path.exists(ext):
                os.makedirs(os.path.join(out, "extension"), exist_ok=True)
                with open(os.path.join(out, "extension", "ext_config.ini"), "a", encoding="utf-8") as f:
                    f.write("\n\n; ---- region %s\n" % tag + open(ext, encoding="utf-8").read())
    for L2, L, rd in lays:
        link_tree(os.path.join(rd, L), os.path.join(out, L2))
        if os.path.isdir(os.path.join(rd, "ui", L)):
            copy_tree(os.path.join(rd, "ui", L), os.path.join(out, "ui", L2))
        own = "layout_%s.kn5" % L
        ent = list(scen)
        if os.path.exists(os.path.join(rd, own)):
            link(os.path.join(rd, own), os.path.join(out, "layout_%s.kn5" % L2))
            ent.append("layout_%s.kn5" % L2)
        with open(os.path.join(out, "models_%s.ini" % L2), "w", encoding="utf-8", newline="") as f:
            f.write(models(ent))
    json.dump([L2 for L2, _, _ in lays], open(os.path.join(out, "layouts.json"), "w", encoding="utf-8"), indent=1)
    merged_maps(out, lays)
    n = sum(len(fs) for _, _, fs in os.walk(out))
    size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(out) for f in fs)
    print("merged %d region(s): %d scenery kn5, %d layouts, %d files, %.2f GB -> %s" % (
        len(regions), len(scen), len(lays), n, size / 1e9, out))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
