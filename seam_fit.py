"""
seam_fit.py - merged map: a region built later takes over the heights of the regions already built where they touch
(trackcfg "fit_to": [kn5 paths, relative to this folder]).

Every region solves its road and terrain heights on its own, so the same road came out at two heights where two regions
meet (v97: 1.41 m on 7309 towards Ocs, 0.88 m near Varoslod). Here, just before the .kn5 is written and after the
overlap has been cut off, the height difference is measured along the whole contact zone (road on road, ground on
ground) and everything of this region - roads, ground, houses, trees, dummies, AI lines - is moved by it, fading out
over FADE m. The earlier region is not touched.

  field = fit(records, kn5_paths, log)        -> Field or None
  field.apply(records)                        moves the records' vertices
  field(P (n, 2)) -> (n,) m                   the shift at any point (AI lines, start places, traffic lanes)
"""
import mmap
import re
import struct

import numpy as np

FADE = 170.0          # m: the shift is gone this far from the contact
BIN = 8.0             # m: one measured difference per bin
NEAR = 2.6            # m: surfaces this close are the same place
LAT = 4.0             # m: lattice of the shift field
OVER = -0.008         # m: in the overlap strip this region lies a hair lower (no flicker of two equal surfaces)
MAX_DZ = 6.0          # m: larger differences are two different things (a bridge over a cutting), not a seam
K = 1 << 20


def _i(m, p):
    return struct.unpack_from("<i", m, p)[0]


def _s(m, p):
    n = _i(m, p)
    return m[p + 4:p + 4 + n].decode("utf8", "replace"), p + 4 + n


def kn5_meshes(path):
    """(name, material, vertices (n, 3) Blender axes as a function, faces as a function, (x, y, radius))"""
    fh = open(path, "rb")
    m = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
    v = _i(m, 6)
    p = 10 + (4 if v > 5 else 0)
    n = _i(m, p)
    p += 4
    for _ in range(n):
        _, p = _s(m, p + 4)
        p += 4 + _i(m, p)
    n = _i(m, p)
    p += 4
    mats = []
    for _ in range(n):
        nm, p = _s(m, p)
        _, p = _s(m, p)
        mats.append(nm)
        p += 2 + (4 if v > 4 else 0)
        c = _i(m, p)
        p += 4
        for _ in range(c):
            _, p = _s(m, p)
            p += 40
        c = _i(m, p)
        p += 4
        for _ in range(c):
            _, p = _s(m, p)
            _, p = _s(m, p + 4)
    todo = 1
    while todo:
        todo -= 1
        c = _i(m, p)
        nm, p = _s(m, p + 4)
        todo += _i(m, p)
        p += 5
        if c == 1:
            p += 64
            continue
        p += 3
        nv = _i(m, p)
        vo = p + 4
        p = vo + nv * 44
        ni = _i(m, p)
        io = p + 4
        p = io + ni * 2
        mi = _i(m, p)
        bs = struct.unpack_from("<ffff", m, p + 16)
        p += 33

        def get(vo=vo, nv=nv, io=io, ni=ni):
            A = np.ndarray((nv, 11), "<f4", m, vo)
            return np.c_[A[:, 0], -A[:, 2], A[:, 1]].astype(np.float64), np.ndarray((ni // 3, 3), "<u2", m, io).astype(np.int64)
        yield nm, mats[mi], get, (bs[0], -bs[2], bs[3])


def _kind(name, mat):
    """'road' / 'ground' / None (walls, trees, the invisible skin under the road)"""
    m = re.match(r"^\d*([A-Za-z]+)", name)
    k = m.group(1).upper() if m else ""
    if mat == "tree_collision" or "FAR" in name or k in ("WALL", "TREE", "TREEF", "PLANT"):
        return None
    if mat.startswith("terrain"):
        return "ground"
    return "road" if k == "ROAD" else None


def _sample(T, g=0.8):
    """points on the triangles T (n, 3, 3), about every g m"""
    out = []
    e = np.max([np.linalg.norm(T[:, a, :2] - T[:, b, :2], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], axis=0)
    n = np.clip(np.ceil(e / g), 1, 60).astype(int)
    for k in np.unique(n):
        t = T[n == k]
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
        q = i + j <= k
        a, b = i[q] / k, j[q] / k
        c = 1 - a - b
        for s in range(0, len(t), 20000):
            u = t[s:s + 20000]
            out.append((u[:, None, 0] * a[None, :, None] + u[:, None, 1] * b[None, :, None] +
                        u[:, None, 2] * c[None, :, None]).reshape(-1, 3))
    return np.concatenate(out) if out else np.zeros((0, 3))


def _tops(P):
    """the highest point per 1 m cell -> (keys sorted, z)"""
    k = (np.floor(P[:, 0]).astype(np.int64) + K // 2) * K + np.floor(P[:, 1]).astype(np.int64) + K // 2
    o = np.lexsort((P[:, 2], k))
    k = k[o]
    last = np.r_[k[1:] != k[:-1], True]
    return k[last], P[o][last, 2]


def _coarse(P, c=20.0):
    return np.unique((np.floor(P[:, 0] / c).astype(np.int64) + K // 2) * K + np.floor(P[:, 1] / c).astype(np.int64) + K // 2)


def _grow(keys):
    return np.unique(np.concatenate([keys + a * K + b for a in (-1, 0, 1) for b in (-1, 0, 1)]))


def _within(P, keys, c=20.0):
    k = (np.floor(P[:, 0] / c).astype(np.int64) + K // 2) * K + np.floor(P[:, 1] / c).astype(np.int64) + K // 2
    q = np.searchsorted(keys, k)
    q[q == len(keys)] = 0
    return keys[q] == k


class Field:
    def __init__(self, P, dz, fade=FADE):
        self.P, self.dz, self.fade = P, dz, fade
        self.c = fade
        self.cells = {}
        for n, (a, b) in enumerate(np.floor(P / self.c).astype(int)):
            self.cells.setdefault((a, b), []).append(n)
        self.lat = {}

    def _exact(self, Q):
        """inverse-distance (4th power) mean of the measured differences, faded with the distance to the nearest"""
        out = np.zeros(len(Q))
        key = np.floor(Q / self.c).astype(int)
        u, inv = np.unique(key, axis=0, return_inverse=True)
        inv = inv.ravel()
        for n, (a, b) in enumerate(u):
            js = [j for dx in (-1, 0, 1) for dy in (-1, 0, 1) for j in self.cells.get((a + dx, b + dy), ())]
            if not js:
                continue
            sel = np.nonzero(inv == n)[0]
            for s in range(0, len(sel), 4000):
                q = sel[s:s + 4000]
                d2 = ((Q[q, None] - self.P[None, js]) ** 2).sum(2)
                w = 1.0 / (d2 + 9.0) ** 2
                t = np.clip(1.0 - (np.sqrt(d2.min(1)) - BIN) / (self.fade - BIN), 0.0, 1.0)
                out[q] = (w * self.dz[js][None]).sum(1) / w.sum(1) * t * t * (3 - 2 * t)
        return out

    def __call__(self, Q):
        """bilinear on a LAT m lattice: cheap and the same for every mesh at a place"""
        Q = np.asarray(Q, float).reshape(-1, 2)
        out = np.zeros(len(Q))
        if not len(Q):
            return out
        lo, hi = self.P.min(0) - self.fade, self.P.max(0) + self.fade
        use = np.nonzero(((Q >= lo) & (Q <= hi)).all(1))[0]
        if not len(use):
            return out
        near = np.array([any((a + dx, b + dy) in self.cells for dx in (-1, 0, 1) for dy in (-1, 0, 1))
                         for a, b in np.unique(np.floor(Q[use] / self.c).astype(int), axis=0)])
        u, inv = np.unique(np.floor(Q[use] / self.c).astype(int), axis=0, return_inverse=True)
        use = use[near[inv.ravel()]]
        if not len(use):
            return out
        q = Q[use] / LAT
        i = np.floor(q).astype(np.int64)
        f = q - i
        z = []
        for a, b in ((0, 0), (1, 0), (0, 1), (1, 1)):
            z.append(self._node(i[:, 0] + a, i[:, 1] + b))
        out[use] = (z[0] * (1 - f[:, 0]) + z[1] * f[:, 0]) * (1 - f[:, 1]) + (z[2] * (1 - f[:, 0]) + z[3] * f[:, 0]) * f[:, 1]
        return out

    def _node(self, a, b):
        k = (a + K // 2) * K + b + K // 2
        u, inv = np.unique(k, return_inverse=True)
        miss = np.array([x for x in u.tolist() if x not in self.lat], np.int64)
        if len(miss):
            N = np.c_[miss // K - K // 2, miss % K - K // 2] * LAT
            self.lat.update(zip(miss.tolist(), self._exact(N).tolist()))
        return np.array([self.lat[x] for x in u.tolist()])[inv.ravel()]

    def apply(self, records, log=print):
        n, top = 0, 0.0
        for r in records:
            V = r["V"]
            if not len(V):
                continue
            d = self(V[:, :2])
            q = np.abs(d) > 1e-5
            if q.any():
                V = np.array(V, float)
                V[:, 2] += d
                r["V"] = V
                n += int(q.sum())
                top = max(top, float(np.abs(d).max()))
        log("seam fit: %d vertices moved, at most %.2f m" % (n, top))


def _tri(r):
    F = np.asarray(r["F"], np.int64)
    fm = r.get("face_mat")
    if len(F) and F.shape[1] == 4:
        F = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
        fm = None if fm is None else np.concatenate([fm, fm])
    return F, fm


def fit(records, paths, log=print):
    """measure where this region touches the built ones. Both sides compared per 1 m cell, roads with roads and ground
    with ground; a bin with road in it counts by the road alone"""
    own = []                                              # (kind, triangles)
    for r in records:
        if not len(r["F"]):
            continue
        F, fm = _tri(r)
        V = np.asarray(r["V"], float)
        for mi, mat in enumerate(r["mats"]):
            kd = _kind(str(r["name"]), mat)
            if kd is None:
                continue
            f = F if fm is None else F[np.asarray(fm) == mi]
            if len(f):
                own.append((kd, V, f))
    if not own:
        return None
    occ = _grow(np.unique(np.concatenate([_coarse(V[f].mean(1)) for _, V, f in own])))
    Pb, Db, Wb = [], [], []
    for path in paths:
        other = {"road": [], "ground": []}
        for name, mat, get, (bx, by, br) in kn5_meshes(path):
            kd = _kind(name, mat)
            if kd is None:
                continue
            n_ = int(br // 20) + 1
            if n_ < 12:                                       # cheap look at the mesh's circle first
                g = np.arange(-n_, n_ + 1) * 20.0
                C = np.stack(np.meshgrid(bx + g, by + g), -1).reshape(-1, 2)
                if not _within(C, occ).any():
                    continue
            V, f = get()
            q = _within(V[f].mean(1), occ)
            if q.any():
                other[kd].append(V[f[q]])
        ocO = {k: np.concatenate(v) if v else np.zeros((0, 3, 3)) for k, v in other.items()}
        if not len(ocO["road"]) and not len(ocO["ground"]):
            log("seam fit: no contact with %s" % path)
            continue
        zone = _grow(np.unique(np.concatenate([_coarse(t.mean(1)) for t in ocO.values() if len(t)])))
        for kd in ("road", "ground"):
            T = [V[f[_within(V[f].mean(1), zone)]] for k, V, f in own if k == kd]
            T = [t for t in T if len(t)]
            if not T or not len(ocO[kd]):
                continue
            ka, za = _tops(_sample(np.concatenate(T)))
            kb, zb = _tops(_sample(ocO[kd]))
            dz = np.full(len(ka), np.nan)
            R = int(NEAR)
            off = sorted([(a, b) for a in range(-R, R + 1) for b in range(-R, R + 1) if a * a + b * b <= NEAR * NEAR],
                         key=lambda t: t[0] ** 2 + t[1] ** 2)
            for a, b in off:
                w = np.nonzero(np.isnan(dz))[0]
                kk = ka[w] + a * K + b
                p = np.searchsorted(kb, kk)
                p[p == len(kb)] = 0
                h = kb[p] == kk
                dz[w[h]] = zb[p[h]] - za[w[h]]
            s = np.isfinite(dz) & (np.abs(dz) < MAX_DZ)
            if not s.any():
                continue
            X = np.c_[ka[s] // K - K // 2, ka[s] % K - K // 2] + 0.5
            d = dz[s]
            log("seam fit: %s against %s: %d m2 in contact, step median %.2f, 90 %% %.2f, max %.2f m" % (
                kd, str(path).replace("\\", "/").split("/")[-1], len(d), np.median(np.abs(d)), np.quantile(np.abs(d), 0.9), np.abs(d).max()))
            bk = (np.floor(X[:, 0] / BIN).astype(np.int64) + K // 2) * K + np.floor(X[:, 1] / BIN).astype(np.int64) + K // 2
            o = np.argsort(bk, kind="stable")
            cut = np.nonzero(np.r_[True, bk[o][1:] != bk[o][:-1]])[0]
            for g in np.split(o, cut[1:]):
                if len(g) >= 3:
                    Pb.append(X[g].mean(0))
                    Db.append(float(np.median(d[g])))
                    Wb.append((int(bk[g[0]]), kd))
    if not Pb:
        return None
    road = {k for k, kd in Wb if kd == "road"}
    road = set(_grow(np.array(sorted(road), np.int64)).tolist()) if road else set()      # (and the bins round them)
    keep = [n for n, (k, kd) in enumerate(Wb) if kd == "road" or k not in road]
    log("seam fit: %d places measured (%d on roads)" % (len(keep), sum(Wb[n][1] == "road" for n in keep)))
    return Field(np.array(Pb)[keep], np.array(Db)[keep] + OVER)


def move_dummies(field, dummies):
    """[(name, 4x4 rows, AC axes: x, y up, z = -north)] -> the same, standing on the moved road"""
    out = []
    for name, M in dummies:
        M = [list(r) for r in M]
        M[3][1] += float(field(np.array([[M[3][0], -M[3][2]]]))[0])
        out.append((name, M))
    return out
