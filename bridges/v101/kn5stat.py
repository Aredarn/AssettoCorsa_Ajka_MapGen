"""kn5stat.py <out.json> <kn5> [<kn5> ...]: what each kn5 costs in memory (v101 point 9, read only).
Per file: size, textures (count, MB, by format, by size), vertex / index MB by kind of mesh (drawn / not drawn, trees,
terrain, roads, detail ...), and over all files: the textures that are the same bytes in more than one file."""
import collections
import hashlib
import json
import mmap
import os
import re
import struct
import sys

U = lambda m, p: struct.unpack_from("<i", m, p)[0]          # noqa: E731


def st(m, p):
    n = U(m, p)
    return m[p + 4:p + 4 + n].decode("utf8", "replace"), p + 4 + n


def tex_info(b):
    if b[:4] == b"DDS ":
        h, w, mips = struct.unpack_from("<III", b, 12)[0], struct.unpack_from("<I", b, 16)[0], struct.unpack_from("<I", b, 28)[0]
        pf_flags = struct.unpack_from("<I", b, 80)[0]
        cc = b[84:88].decode("latin1") if pf_flags & 4 else "RGB%d" % struct.unpack_from("<I", b, 88)[0]
        if cc == "DX10":
            cc = "DX10:%d" % struct.unpack_from("<I", b, 128)[0]
        return "dds-" + cc.strip("\0"), w, h, mips
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack_from(">II", b, 16)
        return "png", w, h, 1
    return "other", 0, 0, 0


def kind(nm, mt, rend):
    if not rend:
        return "not_drawn"
    for k, pat in (("trees", r"TREE|^tree"), ("grass", r"GRASS"), ("terrain", r"TERRAIN|^\d*FAR|BACKDROP"), ("road", r"ROAD"),
                   ("phys_wall", r"WALL")):
        if re.search(pat, nm):
            return k
    if mt.startswith("tree"):
        return "trees"
    if mt.startswith(("terrain", "lu_", "crop_")):
        return "terrain"
    if nm.startswith("DETF_"):
        return "detail_far"
    if nm.startswith("DET_"):
        return "detail"
    return "other"


def scan(f):
    fh = open(f, "rb")
    m = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
    v = U(m, 6)
    p = 10 + (4 if v > 5 else 0)
    n = U(m, p)
    p += 4
    tex = []
    for _ in range(n):
        p += 4
        nm, p = st(m, p)
        sz = U(m, p)
        b = m[p + 4:p + 4 + sz]
        p += 4 + sz
        fmt, w, h, mips = tex_info(b)
        tex.append(dict(name=nm, bytes=sz, fmt=fmt, w=w, h=h, mips=mips, md5=hashlib.md5(b).hexdigest()))
    n = U(m, p)
    p += 4
    mats = []
    for _ in range(n):
        nm, p = st(m, p)
        sh, p = st(m, p)
        p += 2 + (4 if v > 4 else 0)
        texs = []
        for q in (0, 1):
            c = U(m, p)
            p += 4
            for _ in range(c):
                _, p = st(m, p)
                p += 40 if q == 0 else 4
                if q:
                    t, p = st(m, p)
                    texs.append(t)
        mats.append((nm, sh, texs))
    geo = collections.defaultdict(lambda: [0, 0, 0, 0])      # kind -> [meshes, vertices, vertex bytes, index bytes]
    todo = 1
    while todo:
        todo -= 1
        c = U(m, p)
        nm, p = st(m, p + 4)
        todo += U(m, p)
        p += 5
        if c == 1:
            p += 64
            continue
        p += 3
        nv = U(m, p)
        p += 4 + nv * 44
        ni = U(m, p)
        p += 4 + ni * 2
        mi = U(m, p)
        rend = m[p + 4 + 4 + 8 + 16]
        p += 4 + 4 + 8 + 16 + 1
        g = geo[kind(nm, mats[mi][0], rend)]
        g[0] += 1
        g[1] += nv
        g[2] += nv * 44
        g[3] += ni * 2
    used = {t for _, _, ts in mats for t in ts}
    return dict(file=os.path.basename(f), size=os.path.getsize(f), textures=tex, materials=len(mats),
                unused_textures=[t["name"] for t in tex if t["name"] not in used], geo={k: v for k, v in geo.items()})


out = sys.argv[1]
R = [scan(f) for f in sys.argv[2:]]
MB = 1 / 2 ** 20
for r in R:
    T = r["textures"]
    byfmt = collections.Counter()
    for t in T:
        byfmt[t["fmt"]] += t["bytes"]
    print("== %s  %.0f MB  textures %d = %.0f MB  materials %d  unused textures %d (%.0f MB)" % (
        r["file"], r["size"] * MB, len(T), sum(t["bytes"] for t in T) * MB, r["materials"], len(r["unused_textures"]),
        sum(t["bytes"] for t in T if t["name"] in set(r["unused_textures"])) * MB))
    print("   by format:", {k: round(v * MB) for k, v in byfmt.most_common()})
    big = sorted(T, key=lambda t: -t["bytes"])[:8]
    print("   biggest:", ["%s %dx%d %s %.1f" % (t["name"], t["w"], t["h"], t["fmt"], t["bytes"] * MB) for t in big])
    print("   geometry MB (vertex + index) by kind:", {k: "%d meshes %.0f+%.0f" % (g[0], g[2] * MB, g[3] * MB) for k, g in
                                                     sorted(r["geo"].items(), key=lambda kv: -kv[1][2])})
allt = [t for r in R for t in r["textures"]]
tot = sum(t["bytes"] for t in allt)
uniq = {}
for t in allt:
    uniq.setdefault(t["md5"], t["bytes"])
print("ALL: textures %.0f MB in %d files, distinct bytes %.0f MB -> shared textures would save %.0f MB" % (
    tot * MB, len(R), sum(uniq.values()) * MB, (tot - sum(uniq.values())) * MB))
names = collections.defaultdict(set)
for t in allt:
    names[t["name"]].add(t["md5"])
print("same name, different bytes:", sum(1 for v in names.values() if len(v) > 1), [k for k, v in names.items() if len(v) > 1][:12])
json.dump(R, open(out, "w"), indent=0)
