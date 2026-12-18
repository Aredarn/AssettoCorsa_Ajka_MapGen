"""
snap_lines.py - after the merge: every AI line, traffic lane and teleport point onto the surface of the finished kn5 files
(each region has its own height profile; v99: up to 3.3 m off on roads another region built).
    snap_lines.py <track dir> <out dir>      writes <out>/<layout>/ai/*.ai, <layout>/data/traffic.json, extension/teleport.lua
    snap_lines.py <track dir> --check        only measures: the gate (exit 1 if more than 0.1 % is off by over 0.3 m)
A point takes the road surface nearest to its own height (so a line on a bridge stays on it); one with no road under it within
6 m takes other collision ground, or else the correction of its neighbours on the line.
"""
import glob
import json
import os
import re
import struct
import sys

import numpy as np

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "bridges")]
import kn5r  # noqa: E402

C, M, REACH = 8.0, 1000003, 12.0
LEVELS = 4                  # road surfaces kept one over the other at a point (bridges)


def surface(files, P):
    """P (n, 3) in AC axes -> (height of the chosen surface or nan, whether it is a road)"""
    roads = np.full((len(P), LEVELS), np.nan)
    other = np.full(len(P), np.nan)
    cxy = np.floor(P[:, [0, 2]] / C).astype(np.int64)
    key = cxy[:, 0] * M + cxy[:, 1]
    order = np.argsort(key, kind="stable")
    ukey, start, cnt = np.unique(key[order], return_index=True, return_counts=True)
    for fn in files:
        for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(fn):
            k = re.match(r"^\d+([A-Z]+)", nm)
            if not k or k[1] == "WALL":
                continue
            V = np.asarray(A[:, :3], float)
            T = V[np.asarray(I).astype(np.int64)]
            lo, hi = np.floor(T[:, :, [0, 2]].min(1) / C).astype(np.int64), np.floor(T[:, :, [0, 2]].max(1) / C).astype(np.int64)
            span = hi - lo
            row = 0 if k[1] == "ROAD" else 1
            for dx in range(int(span[:, 0].max()) + 1):
                for dy in range(int(span[:, 1].max()) + 1):
                    t = np.nonzero((span[:, 0] >= dx) & (span[:, 1] >= dy))[0]
                    kk = (lo[t, 0] + dx) * M + lo[t, 1] + dy
                    u = np.minimum(np.searchsorted(ukey, kk), len(ukey) - 1)
                    ok = ukey[u] == kk
                    t, u = t[ok], u[ok]
                    if not len(t):
                        continue
                    for a in range(0, len(t), 20000):
                        ta, ua = t[a:a + 20000], u[a:a + 20000]
                        c = cnt[ua]
                        ti = np.repeat(ta, c)
                        off = np.arange(len(ti)) - np.repeat(np.cumsum(c) - c, c)
                        pi = order[np.repeat(start[ua], c) + off]
                        q, (p0, p1, p2) = P[pi], (T[ti, 0], T[ti, 1], T[ti, 2])
                        dn = (p1[:, 2] - p2[:, 2]) * (p0[:, 0] - p2[:, 0]) + (p2[:, 0] - p1[:, 0]) * (p0[:, 2] - p2[:, 2])
                        dn = np.where(np.abs(dn) > 1e-9, dn, np.nan)
                        with np.errstate(invalid="ignore"):
                            w0 = ((p1[:, 2] - p2[:, 2]) * (q[:, 0] - p2[:, 0]) + (p2[:, 0] - p1[:, 0]) * (q[:, 2] - p2[:, 2])) / dn
                            w1 = ((p2[:, 2] - p0[:, 2]) * (q[:, 0] - p2[:, 0]) + (p0[:, 0] - p2[:, 0]) * (q[:, 2] - p2[:, 2])) / dn
                        z = (w0 * p0[:, 1] + w1 * p1[:, 1] + (1 - w0 - w1) * p2[:, 1])
                        g = (w0 >= -1e-5) & (w1 >= -1e-5) & (w0 + w1 <= 1 + 1e-5) & (np.abs(z - q[:, 1]) < REACH)
                        if not g.any():
                            continue
                        pi, z = pi[g], z[g]
                        # surfaces within 0.4 m of each other (asphalt over its lower collision skin) count as one, the upper
                        for i, v in zip(pi.tolist(), z.tolist()):
                            if row:
                                if not abs(other[i] - P[i, 1]) < abs(v - P[i, 1]):
                                    other[i] = v
                                continue
                            for q in range(LEVELS):
                                b = roads[i, q]
                                if b != b or abs(v - b) <= 0.4:
                                    roads[i, q] = v if b != b else max(v, b)
                                    break
        print("  ", os.path.basename(fn), "points with a road: %d of %d" % (np.isfinite(roads[:, 0]).sum(), len(P)), flush=True)
    return roads, other


def choose(P, roads, other):
    """one level per point of a line: near the line's own height, and without jumps - a road keeps to the bridge it has
    climbed onto (v99: the traffic of road 8 hopped between a deck and the road under it)"""
    Z = np.where(np.isfinite(roads[:, :1]), roads, np.c_[np.where(np.abs(other - P[:, 1]) < 6.0, other, np.nan), np.full((len(P), LEVELS - 1), np.nan)])
    if not np.isfinite(Z[:, 1]).any():
        z = Z[:, 0]
        return np.where(np.abs(z - P[:, 1]) < 6.0, z, np.nan)
    ds = np.r_[1.0, np.maximum(np.hypot(*np.diff(P[:, [0, 2]], axis=0).T), 0.5)]
    own = 0.02 * np.abs(Z - P[:, 1:2])
    cost, back, last = np.zeros(LEVELS), np.zeros((len(P), LEVELS), int), None
    lev = []                                                  # the points with any surface at all
    run = 0.0
    for i in range(len(P)):
        run += ds[i]
        if not np.isfinite(Z[i]).any():
            continue
        c = np.where(np.isfinite(Z[i]), own[i], np.inf)
        if last is None:
            cost = c
        else:
            t = np.where(np.isfinite(Z[last])[:, None], np.maximum(0.0, np.abs(Z[i][None] - Z[last][:, None]) - 0.12 * run), np.inf)
            t = np.where(np.isfinite(t), t, np.inf) + cost[:, None]
            back[i] = t.argmin(0)
            cost = t.min(0) + c
        last, run = i, 0.0
        lev.append(i)
    z = np.full(len(P), np.nan)
    if lev:
        k = int(np.argmin(cost))
        for i in lev[::-1]:
            z[i] = Z[i, k]
            k = int(back[i, k])
    return z


def clean(P, d):
    """corrections that would put a new step into the line (> 25 %: a lane whose edge misses the bridge deck and finds the
    road below): dropped as a whole run between two such steps, the neighbours' correction instead"""
    d = fill(d)
    ds = np.maximum(np.hypot(*np.diff(P[:, [0, 2]], axis=0).T), 0.5)
    for _ in range(20):
        g0, g1 = np.diff(P[:, 1]) / ds, np.diff(P[:, 1] + d) / ds
        b = np.nonzero((np.abs(g1) > 0.25) & (np.abs(g1) > np.abs(g0) + 0.05))[0]
        if not len(b):
            break
        x = d.copy()
        i = int(b[0])
        j = int(b[b <= i + 25].max())
        x[max(0, i - 1):min(len(d), j + 3)] = np.nan
        d = fill(x)
    return d


def read_ai(f):
    b = bytearray(open(f, "rb").read())
    n = struct.unpack_from("<4i", b)[1]
    return b, np.frombuffer(b, "<f4", n * 5, 16).reshape(n, 5)


def fill(d):
    """nan corrections from the neighbours along the line"""
    g = np.isfinite(d)
    return np.interp(np.arange(len(d)), np.nonzero(g)[0], d[g]) if g.any() else np.zeros(len(d))


def main(src, out):
    src = src.replace("\\", "/")
    L = []                                                  # (kind, file, index, points)
    J = {}
    for f in sorted(glob.glob(src + "/*/ai/*.ai")):
        L.append(("ai", f, 0, read_ai(f)[1][:, :3].astype(float)))
    for f in sorted(glob.glob(src + "/*/data/traffic.json")):
        J[f] = json.load(open(f, encoding="utf-8"))
        L += [("traffic", f, i, np.array(ln["points"], float)) for i, ln in enumerate(J[f]["lanes"]) if ln.get("points")]
    tp = src + "/extension/teleport.lua"
    lua = open(tp, encoding="utf-8").read() if os.path.exists(tp) else ""
    rx = re.compile(r'^(  \{"[^"]*", )([-\d.]+), ([-\d.]+), ([-\d.]+),', re.M)
    if lua:
        L.append(("teleport", tp, 0, np.array([[float(v) for v in q[1:]] for q in rx.findall(lua)])))
    A = np.vstack([q[3] for q in L])
    U, inv = np.unique(np.round(A, 2), axis=0, return_inverse=True)
    inv = inv.ravel()
    print("%d lines, %d points, %d different" % (len(L), len(A), len(U)), flush=True)
    roads, other = surface(sorted(glob.glob(src + "/*scenery.kn5")), U)
    a0, rep, memo = 0, {}, {}
    for kind, f, i, P in L:
        ix = inv[a0:a0 + len(P)]
        a0 += len(P)
        mk = P.tobytes()                                      # (the layouts of a region share their lines)
        if mk not in memo:
            memo[mk] = choose(P, roads[ix], other[ix]) - P[:, 1]
        d, r = memo[mk], np.isfinite(roads[ix, 0])
        s = rep.setdefault(kind, [0, 0, 0, 0, 0.0, []])
        k = np.isfinite(d)
        s[0] += len(P); s[1] += int((np.abs(d[k]) > 0.3).sum()); s[2] += int((~k).sum()); s[3] += int((k & ~r).sum())
        if k.any():
            s[4] = max(s[4], float(np.abs(d[k]).max()))
        q = int((np.abs(d[k]) > 0.3).sum())
        if q:
            s[5].append((q, os.path.relpath(f, src).split(os.sep)[0]))
        if (mk, 1) not in memo:
            memo[mk, 1] = clean(P, d)
        P[:, 1] += memo[mk, 1]
    bad = False
    for kind, s in rep.items():
        c = {}
        for q, n in s[5]:
            c[n] = c.get(n, 0) + q
        print("%-9s %8d points: off by more than 0.3 m %d (max %.2f), not on a road %d, nothing under them %d | %s" % (
            kind, s[0], s[1], s[4], s[3], s[2], ", ".join("%s %d" % t for t in sorted(c.items(), key=lambda t: -t[1])[:8])))
        bad |= s[1] > 0.001 * s[0]
    if out == "--check":
        return 1 if bad else 0

    def put(f, data):
        t = out + "/" + os.path.relpath(f, src).replace("\\", "/")
        os.makedirs(os.path.dirname(t), exist_ok=True)
        with open(t + ".new", "wb") as o:                   # never through a hard link to an installed file
            o.write(data)
        os.replace(t + ".new", t)
    for kind, f, i, P in L:
        if kind == "ai":
            b, a = read_ai(f)
            a = a.copy()
            a[:, 1] = P[:, 1]
            b[16:16 + a.nbytes] = a.astype("<f4").tobytes()
            put(f, b)
        elif kind == "traffic":
            J[f]["lanes"][i]["points"] = np.round(P, 2).tolist()
        else:
            it = iter(P)
            put(f, rx.sub(lambda m: "%s%s, %.2f, %s," % (m[1], m[2], next(it)[1], m[4]), lua).encode("utf-8"))
    for f, j in J.items():
        put(f, json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
