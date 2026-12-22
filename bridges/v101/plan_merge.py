"""plan_merge.py: which drawn meshes of a kn5 go together (drawmerge.py does it; mergesim3.py only counts).
H columns: depth act cast vis transp nv ntri mat layer lodIn lodOut x y z r renderable"""
import numpy as np
A_MAP = 2.5e9          # m2 of map
K = 10000.0            # triangles that cost as much as one draw call (the PCs are CPU-bound, the GPU is at 30-40 %)
SHADOW = 3.0           # the shadow maps draw a caster up to three times
ITER = 0.015           # a mesh out of range still costs its distance test
NV, NT = 57000, 40000  # (v100's largest meshes: 57673 vertices, 42222 triangles: they work in the game)
KEEP = ("det_water", "det_beacon_red", "tree_collision")      # one lake one level; CSP makes one light per beacon mesh
BIG, BIG_PHYS = 20000, 6000


def lod_class(lo, r):
    """the distance without the mesh's own radius (ac_package.draw_distance adds it)"""
    if lo <= 0:
        return 0
    for d in (170, 2200):
        if abs(lo - d) < 0.5:
            return d
    c = min((900, 1800, 4500, 5500), key=lambda d: abs(lo - r - d))
    return c if abs(lo - r - c) < 400 else int(round(lo / 250.0)) * 250


def _ball(X, r):
    lo = (X - r[:, None]).min(0); hi = (X + r[:, None]).max(0); c = (lo + hi) / 2
    return c, float((np.sqrt(((X - c) ** 2).sum(1)) + r).max())


def cost(D, R, T, cast):
    if D <= 0:
        p = 0.21 + 0.32 * R / 12000.0
    else:
        p = min(1.0, 10 * np.pi * (D + 2 * R) ** 2 / A_MAP) * 0.3
    c = p * (1 + T / K) + ITER
    if cast:
        c += SHADOW * min(1.0, 10 * np.pi * (400 + 2 * R) ** 2 / A_MAP) * (1 + T / K)
    return c


def _split(ix, H, D, cast):
    X = H[ix][:, [11, 12, 13]]; r = H[ix, 14]; T = H[ix, 6].sum()
    c, R = _ball(X, r)
    if len(ix) == 1:
        return cost(D, R, T, cast), [ix]
    ok = H[ix, 5].sum() <= NV and T <= NT and R <= (6000 if D <= 0 else max(0.5 * D, 150))
    me = cost(D, R, T, cast) if ok else 1e30
    a = int(np.argmax(np.ptp(X[:, [0, 2]], axis=0))) * 2
    o = ix[np.argsort(X[:, a], kind="stable")]; w = np.cumsum(H[o, 6] + 50)
    k = int(np.clip(np.searchsorted(w, w[-1] / 2), 1, len(o) - 1))
    c1, l1 = _split(o[:k], H, D, cast); c2, l2 = _split(o[k:], H, D, cast)
    return (me, [ix]) if me <= c1 + c2 else (c1 + c2, l1 + l2)


def plan(names, H, mats):
    """groups (lists of node numbers) of two or more drawn meshes to be drawn as one; every other node stays as it is"""
    G = {}
    for i, (n, h) in enumerate(zip(names, H)):
        if h[0] != 1 or not (h[15] and h[3] and h[1]) or h[4] or h[6] == 0:      # (hidden, transparent: sorted by their middle)
            continue
        if mats[int(h[7])] in KEEP or h[6] >= (BIG_PHYS if n[:1].isdigit() else BIG):
            continue
        G.setdefault((int(h[7]), lod_class(h[10], h[14]), int(h[2]), int(h[8]), float(h[9])), []).append(i)
    out = []
    for k, ix in G.items():
        if len(ix) > 1:
            out += [(k, g) for g in _split(np.array(ix), H, k[1], k[2])[1] if len(g) > 1]
    return out


def group_lod(H, g, c, r):
    """lodOut of the joined mesh (centre c, radius r): whoever is within a member's distance is within this one's, whether the
    game measures to the middle of a mesh or to the edge of its sphere"""
    if (H[g, 10] <= 0).any():
        return 0.0
    return float((np.sqrt(((H[g][:, 11:14] - c) ** 2).sum(1)) + H[g, 10] + np.maximum(H[g, 14] - r, 0.0)).max()) + 0.01
