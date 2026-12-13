"""
kn5_writer.py - writes Assetto Corsa .kn5 files (format version 6) without KS Editor.

The layout was worked out from real, installed Kunos tracks (read-only), not from third-party code:
  header   'sc6969' + int32 version (6) + int32 0
  textures int32 count, then per texture: int32 type (1) + string name + int32 size + embedded DDS bytes
  material int32 count, then per material: string name, string shader, byte blendMode, byte alphaTest,
           int32 depthMode, int32 nProps {string name, float value, 9 floats}, int32 nTex {string slot, int32 index, string file}
  nodes    kind int32 (1 dummy, 2 mesh), string name, int32 childCount, byte active
           dummy : 16 floats (row-vector matrix: rows = X, Y, Z axes, then translation)
           mesh  : 3 bytes (castShadow, visible, transparent), int32 nVerts, nVerts x 44 bytes
                   (pos 3f, normal 3f, uv 2f with v flipped, tangent 3f), int32 nIndices, uint16 indices,
                   int32 materialId, int32 layer, float lodIn, float lodOut, bounding sphere (3f centre + float radius),
                   byte renderable
Coordinates are the FBX / AC space: Y up, right-handed, counter-clockwise front faces.
"""
import io
import os
import struct
import hashlib

import numpy as np
from PIL import Image

MAX_VERTS = 65000       # meshes use 16-bit indices


# ------------------------------------------------------------------ DDS (DXT1 / DXT5 with mip chain)
def _compress_level(img, fmt):
    w, h = img.size
    pw, ph = (w + 3) // 4 * 4, (h + 3) // 4 * 4
    if (pw, ph) != (w, h):
        canvas = Image.new("RGBA", (pw, ph))
        canvas.paste(img, (0, 0))
        img = canvas
    buf = io.BytesIO()
    img.save(buf, format="DDS", pixel_format=fmt)
    return buf.getvalue()[128:]


def make_dds(img, fmt="DXT1", mips=True):
    """PIL image -> DDS bytes (block compressed, full mip chain)"""
    img = img.convert("RGBA")
    w, h = img.size
    w4, h4 = (w + 3) // 4 * 4, (h + 3) // 4 * 4
    if (w4, h4) != (w, h):
        img = img.resize((w4, h4), Image.LANCZOS)
    levels = [img]
    if fmt == "DXT5":
        # alpha-tested textures (trees, crops): downsample with premultiplied alpha (no dark / white halos), then
        # rescale each mip's alpha so the share of texels above the 0.5 cut-off stays that of the full-size
        # image. Plain box mips let thin trunks and leaf edges fade below the cut-off: trees lost their trunks
        # (floating crowns) and turned into noisy, holey blobs at a distance.
        a0 = np.asarray(img)[..., 3]
        cov0 = float((a0 > 127).mean())
        base = img.convert("RGBa")
        cur = base
        while mips and (cur.width > 1 or cur.height > 1):
            cur = cur.resize((max(1, cur.width // 2), max(1, cur.height // 2)), Image.BOX)
            lv = np.asarray(cur.convert("RGBA")).copy()
            al = lv[..., 3].astype(np.float32)
            if cov0 > 0 and al.max() > 0:
                lo, hi = 0.25, 8.0
                for _ in range(16):                       # bisection on the alpha scale
                    mid = (lo + hi) / 2
                    if float((np.clip(al * mid, 0, 255) > 127).mean()) < cov0:
                        lo = mid
                    else:
                        hi = mid
                lv[..., 3] = np.clip(al * hi, 0, 255).astype(np.uint8)
            levels.append(Image.fromarray(lv, "RGBA"))
            cur = Image.fromarray(lv, "RGBA").convert("RGBa")
    while mips and (levels[-1].width > 1 or levels[-1].height > 1):
        p = levels[-1]
        levels.append(p.resize((max(1, p.width // 2), max(1, p.height // 2)), Image.BOX))
    payload = b"".join(_compress_level(l, fmt) for l in levels)
    block = 8 if fmt == "DXT1" else 16
    linear = (w4 // 4) * (h4 // 4) * block
    header = (b"DDS " + struct.pack("<7I", 124, 0xA1007, h4, w4, linear, 0, len(levels)) + b"\0" * 44 +
              struct.pack("<II4s5I", 32, 4, fmt.encode(), 0, 0, 0, 0, 0) + struct.pack("<5I", 0x401008, 0, 0, 0, 0))
    return header + payload


def dds_cached(src_png, cache_dir, fmt, flip_green=False):
    """DDS bytes for a PNG, cached on disk (compressing the big textures takes a while)"""
    st = os.stat(src_png)
    ver = "mip2" if fmt == "DXT5" else ""                # bump when the encoder changes
    key = hashlib.md5(("%s|%d|%d|%s|%s|%s" % (os.path.abspath(src_png), st.st_size, int(st.st_mtime), fmt, flip_green, ver))
                      .encode()).hexdigest()[:12]
    cp = os.path.join(cache_dir, os.path.splitext(os.path.basename(src_png))[0] + "_" + key + ".dds")
    if os.path.exists(cp):
        return open(cp, "rb").read()
    img = Image.open(src_png)
    if flip_green:                                   # OpenGL (Blender) normal map -> DirectX (Assetto Corsa)
        a = np.asarray(img.convert("RGBA")).copy()
        a[..., 1] = 255 - a[..., 1]
        img = Image.fromarray(a, "RGBA")
    data = make_dds(img, fmt)
    os.makedirs(cache_dir, exist_ok=True)
    open(cp, "wb").write(data)
    return data


# ------------------------------------------------------------------ geometry helpers
def normals_tangents(V, F, UV):
    """area-weighted vertex normals and UV-derived tangents. V (n,3) float64, F (m,3) int, UV (n,2)"""
    n = len(V)
    p0, p1, p2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    fn = np.cross(p1 - p0, p2 - p0)
    idx = F.ravel()
    N = np.stack([np.bincount(idx, weights=np.repeat(fn[:, c], 3), minlength=n) for c in range(3)], axis=1)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    N = np.where(ln > 1e-12, N / np.maximum(ln, 1e-12), np.array([0.0, 1.0, 0.0]))
    e1, e2 = p1 - p0, p2 - p0
    d1, d2 = UV[F[:, 1]] - UV[F[:, 0]], UV[F[:, 2]] - UV[F[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    ft = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det[:, None]
    T = np.stack([np.bincount(idx, weights=np.repeat(ft[:, c], 3), minlength=n) for c in range(3)], axis=1)
    T = T - N * np.sum(N * T, axis=1, keepdims=True)                         # orthogonalise against the normal
    lt = np.linalg.norm(T, axis=1, keepdims=True)
    fallback = np.cross(N, np.array([0.0, 0.0, 1.0]))
    fallback = np.where(np.linalg.norm(fallback, axis=1, keepdims=True) > 1e-6, fallback, np.array([1.0, 0.0, 0.0]))
    T = np.where(lt > 1e-9, T / np.maximum(lt, 1e-12), fallback / np.maximum(np.linalg.norm(fallback, axis=1, keepdims=True), 1e-12))
    return N, T


def split_by_vertex_limit(F, limit=MAX_VERTS):
    """yield index arrays of faces so that every part uses at most `limit` distinct vertices"""
    if len(F) == 0:
        return
    if len(np.unique(F)) <= limit:
        yield np.arange(len(F))
        return
    half = len(F) // 2
    for part in (np.arange(0, half), np.arange(half, len(F))):
        for sub in split_by_vertex_limit(F[part], limit):
            yield part[sub]


import os as _os
WELD = _os.environ.get("KN5_WELD", "1") != "0"
PHYS_MAX_TRIS = 20000     # collision meshes: AC drops triangles past index 65535 (cars fall through there);
PHYS_MAX_EXT = 1000.0     # modders keep road/terrain colliders under ~20k triangles and under 1 km across


def split_spatial(F, V, max_tris=PHYS_MAX_TRIS, max_ext=PHYS_MAX_EXT, limit=MAX_VERTS):
    """yield index arrays of faces in compact pieces: at most `max_tris` triangles, `limit` vertices and
    `max_ext` metres across (top view, AC x/z); cut at the median along the longer side"""
    if len(F) == 0:
        return
    C = V[F].mean(axis=1)[:, [0, 2]]
    stack = [np.arange(len(F))]
    while stack:
        idx = stack.pop()
        ext = C[idx].max(axis=0) - C[idx].min(axis=0)
        if len(idx) <= max_tris and ext.max() <= max_ext and len(np.unique(F[idx])) <= limit:
            yield idx
            continue
        ax = int(np.argmax(ext))
        order = idx[np.argsort(C[idx, ax], kind="stable")]
        half = len(order) // 2
        stack += [order[half:], order[:half]]


# ------------------------------------------------------------------ the writer
def _s(text):
    b = text.encode("utf-8")
    return struct.pack("<i", len(b)) + b


class KN5Writer:
    def __init__(self, root_name):
        self.root_name = root_name
        self.textures = {}                  # name -> dds bytes
        self.materials = []                 # dicts
        self.mat_index = {}
        import tempfile
        self.nodes = tempfile.TemporaryFile(dir=os.path.dirname(os.path.abspath(__file__)))   # serialized child nodes
        self.n_nodes = 0
        self.stats = {"meshes": 0, "dummies": 0, "verts": 0, "tris": 0}

    def add_texture(self, name, dds_bytes):
        self.textures.setdefault(name, dds_bytes)

    def add_material(self, name, shader, props, slots, alpha_test=False, blend=0, depth=0):
        if name in self.mat_index:
            return self.mat_index[name]
        self.mat_index[name] = len(self.materials)
        self.materials.append(dict(name=name, shader=shader, props=props, slots=slots, alpha=alpha_test,
                                   blend=blend, depth=depth))
        return self.mat_index[name]

    def add_dummy(self, name, matrix_rows):
        """matrix_rows: 4x4 row-vector matrix in AC space (rows: X axis, Y axis, Z axis, translation)"""
        flat = [float(v) for row in matrix_rows for v in row]
        self.n_nodes += 1
        self.nodes.write(struct.pack("<i", 1) + _s(name) + struct.pack("<iB", 0, 1) + struct.pack("<16f", *flat))
        self.stats["dummies"] += 1

    def add_mesh(self, name, V, N, UV, T, F, material, cast_shadow=0, transparent=0, renderable=1, lod=(0.0, 0.0)):
        """V,N,T (n,3) in AC space; UV (n,2) already in KN5 convention (v flipped); F (m,3) int"""
        n = len(V)
        assert n <= 65535 and len(F) > 0, (name, n)
        vb = np.empty((n, 11), "<f4")
        vb[:, 0:3], vb[:, 3:6], vb[:, 6:8], vb[:, 8:11] = V, N, UV, T
        if WELD and n > 3:
            # v94: vertices whose position, normal, uv and tangent are bit-identical are one vertex (no visual change)
            vv = np.ascontiguousarray(vb).view(np.dtype((np.void, 44))).ravel()
            _, first, inv = np.unique(vv, return_index=True, return_inverse=True)
            if len(first) < n:
                order = np.argsort(first, kind="stable")              # keep the first-occurrence order
                rank = np.empty(len(first), np.int64)
                rank[order] = np.arange(len(first))
                vb = np.ascontiguousarray(vb[first[order]])
                F = rank[inv.ravel()][np.asarray(F)]
                self.stats["welded"] = self.stats.get("welded", 0) + (n - len(vb))
                n = len(vb)
                V = V[first[order]]
        lo, hi = V.min(axis=0), V.max(axis=0)
        c = (lo + hi) / 2
        r = float(np.linalg.norm(V - c, axis=1).max())
        out = io.BytesIO()
        out.write(struct.pack("<i", 2) + _s(name) + struct.pack("<iB", 0, 1))
        out.write(struct.pack("<3B", cast_shadow, 1, transparent))
        out.write(struct.pack("<i", n))
        out.write(vb.tobytes())
        out.write(struct.pack("<i", F.size))
        out.write(F.astype("<u2").tobytes())
        out.write(struct.pack("<i", self.mat_index[material]))
        out.write(struct.pack("<i2f3ff", 0, lod[0], lod[1], float(c[0]), float(c[1]), float(c[2]), r))
        out.write(struct.pack("<B", renderable))
        self.n_nodes += 1
        self.nodes.write(out.getvalue())
        self.stats["meshes"] += 1
        self.stats["verts"] += n
        self.stats["tris"] += len(F)

    def write(self, path):
        with open(path, "wb") as f:
            f.write(b"sc6969" + struct.pack("<I", 6) + struct.pack("<i", 0))
            f.write(struct.pack("<i", len(self.textures)))
            for name, data in self.textures.items():
                f.write(struct.pack("<i", 1) + _s(name) + struct.pack("<i", len(data)) + data)
            f.write(struct.pack("<i", len(self.materials)))
            for m in self.materials:
                f.write(_s(m["name"]) + _s(m["shader"]) + struct.pack("<2B", m["blend"], 1 if m["alpha"] else 0))
                f.write(struct.pack("<i", m["depth"]))
                f.write(struct.pack("<i", len(m["props"])))
                for pn, pv in m["props"]:
                    f.write(_s(pn) + struct.pack("<f", pv) + b"\0" * 36)
                f.write(struct.pack("<i", len(m["slots"])))
                for i, (slot, tex) in enumerate(m["slots"]):
                    f.write(_s(slot) + struct.pack("<i", i) + _s(tex))
            # root dummy with identity matrix, every other node is its child
            f.write(struct.pack("<i", 1) + _s(self.root_name) + struct.pack("<iB", self.n_nodes, 1))
            f.write(struct.pack("<16f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1))
            import shutil
            self.nodes.seek(0)
            shutil.copyfileobj(self.nodes, f, 1 << 22)
            self.nodes.close()
        return os.path.getsize(path)


# ------------------------------------------------------------------ material presets (property sets copied from
# materials of installed Kunos tracks)
NM_PROPS = lambda amb, dif, spec, exp: [
    ("ksAmbient", amb), ("ksDiffuse", dif), ("ksSpecular", spec), ("ksSpecularEXP", exp), ("ksEmissive", 0.0),
    ("ksAlphaRef", 0.0), ("fresnelC", 0.0), ("fresnelEXP", 0.0), ("nmObjectSpace", 0.0), ("isAdditive", 0.0),
    ("fresnelMaxLevel", 0.0), ("boh", 0.0)]
PERPIXEL_PROPS = lambda amb, dif: [
    ("ksAmbient", amb), ("ksDiffuse", dif), ("ksSpecular", 0.0), ("ksSpecularEXP", 10.0), ("ksEmissive", 0.0),
    ("ksAlphaRef", 0.0)]
TREE_PROPS = lambda amb, dif, ref: [
    ("ksAmbient", amb), ("ksDiffuse", dif), ("ksSpecular", 0.0), ("ksSpecularEXP", 10.0), ("ksEmissive", 0.0),
    ("ksAlphaRef", ref)]
