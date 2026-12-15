"""
ai_lines.py - AI spline (ai/fast_lane.ai) and minimap (map.png + data/map.ini) for every layout.

fast_lane.ai, version 7, little-endian - the layout read back from the installed Kunos tracks (magione, imola,
nordschleife...):
    int32 7, int32 n, int32 0 (lap time), int32 0 (sample count)
    n x { float x, y, z (AC world, Y up); float cumulative length; int32 index }
    int32 n
    n x 18 floats { speed m/s, gas 0..1, brake 0..1, obsolete lat G, radius m, side left m, side right m, camber,
                    direction (+-1), normal x y z, segment length, forward x y z, tag, grade (= forward.y) }
    int32 1 (has grid), float3 max (x, 0, z), float3 min (x, 0, z) = point bounds +-350 m, int32 10 (points per
    cell), float 10.0 (cell size), int32 columns (x), then per column: int32 rows (z), per cell: int32 10 + the 10
    nearest point indices sorted by distance from the cell centre (min + (i + 0.5) * 10).
Positions: Blender scene (x, y, z) -> AC (x, z, -y), as ac_package.to_ac.

map.ini (Kunos): pixel = (x + X_OFFSET) / SCALE_FACTOR, (z + Z_OFFSET) / SCALE_FACTOR, offsets include the margin in
metres; WIDTH / HEIGHT = image size in pixels.
"""
import os
import math
import struct

import numpy as np

PAD = 100.0            # Kunos use 350 m; the AI only needs the grid near the road, and every cell costs 44 bytes
CELL = 10.0
NEAR = 10


def to_ac(P):
    P = np.asarray(P, np.float64)
    return np.c_[P[:, 0], P[:, 2], -P[:, 1]]


def speeds(x, y, z, closed=True, a_lat=6.0, a_brake=6.0, a_acc=2.8, v_max=50.0, v_cap=None):
    """target speed per point: lateral grip limit from the curvature, then braking / acceleration passes.
    v_cap: optional per-point limit (traffic: speed limits)"""
    n = len(x)
    P = np.c_[x, y]
    a = np.roll(P, 1, 0) if closed else np.r_[P[:1], P[:-1]]
    c = np.roll(P, -1, 0) if closed else np.r_[P[1:], P[-1:]]
    # curvature from three points 8 samples apart (smooth)
    k8 = 4
    a = np.roll(P, k8, 0)
    c = np.roll(P, -k8, 0)
    ab = np.hypot(*(P - a).T); bc = np.hypot(*(c - P).T); ca = np.hypot(*(c - a).T)
    cross = np.abs((P[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (P[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]))
    kappa = 2 * cross / np.maximum(ab * bc * ca, 1e-6)
    sgn = np.sign((P[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (P[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]))
    v = np.minimum(np.sqrt(a_lat / np.maximum(kappa, 1e-6)), v_max)
    if v_cap is not None:
        v = np.minimum(v, v_cap)
    seg = np.hypot(np.diff(np.r_[x, x[:1]]), np.diff(np.r_[y, y[:1]]))
    for _ in range(3):                                   # closed loop: a few laps of both passes
        for i in range(n - 1, -1, -1):                   # braking: v_i^2 <= v_{i+1}^2 + 2 a d
            j = (i + 1) % n
            v[i] = min(v[i], math.sqrt(v[j] ** 2 + 2 * a_brake * seg[i]))
        for i in range(n):                               # acceleration
            j = (i + 1) % n
            v[j] = min(v[j], math.sqrt(v[i] ** 2 + 2 * a_acc * seg[i]))
    return v, kappa, sgn


def nearest_grid(P_scene):
    """the spatial grid of one closed line: (W, H, (W * H, NEAR) point indices sorted by distance from the cell centre).
    Every layout is the same loop started elsewhere, so this is made once per line and write_ai renumbers it (v98:
    it took 1.5 min in each of the Bakony's 16 layouts)"""
    from mathutils import kdtree
    P = to_ac(P_scene)
    n = len(P)
    mn, mx, W, H = _bounds(P)
    kd = kdtree.KDTree(n)
    for k in range(n):
        kd.insert((P[k, 0], P[k, 2], 0.0), k)
    kd.balance()
    out = np.empty((W * H, NEAR), np.int32)
    q = 0
    for i in range(W):
        px = mn[0] + (i + 0.5) * CELL
        for j in range(H):
            out[q] = [h[1] for h in kd.find_n((px, mn[1] + (j + 0.5) * CELL, 0.0), NEAR)]
            q += 1
    return W, H, out


def _bounds(P):
    mn = np.array([P[:, 0].min() - PAD, P[:, 2].min() - PAD])
    mx = np.array([P[:, 0].max() + PAD, P[:, 2].max() + PAD])
    return mn, mx, int((mx[0] - mn[0]) // CELL), int((mx[1] - mn[1]) // CELL)


def write_ai(path, P_scene, half_l, half_r, v, kappa, turn, log=print, grid=None, start=0):
    """grid: nearest_grid() of the same closed line before it was rolled to begin at its point `start` (None: made here)
    P_scene (n, 3) Blender scene coordinates of the AI line (closed loop, in driving order);
    half_l / half_r (n,): metres from the line to the left / right road edge"""
    P = to_ac(P_scene)
    n = len(P)
    nxt = np.roll(P, -1, 0)
    seg = np.linalg.norm(nxt - P, axis=1)
    cum = np.r_[0, np.cumsum(seg)[:-1]]
    fwd = (nxt - np.roll(P, 1, 0))
    fwd /= np.maximum(np.linalg.norm(fwd, axis=1, keepdims=True), 1e-9)
    side = np.cross(fwd, np.array([0.0, 1.0, 0.0]))
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    nrm = np.cross(side, fwd)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    nrm *= np.sign(nrm[:, 1:2] + 1e-9)
    dv = np.roll(v, -1) - v
    gas = np.clip(np.where(dv >= -0.02, 0.35 + 6.0 * dv, 0.0), 0, 1)
    brake = np.clip(np.where(dv < -0.02, -4.0 * dv, 0.0), 0, 1)
    radius = np.minimum(1.0 / np.maximum(kappa, 1e-6), 100000.0)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out = bytearray()
    out += struct.pack("<4i", 7, n, 0, 0)
    for k in range(n):
        out += struct.pack("<4fi", P[k, 0], P[k, 1], P[k, 2], cum[k], k)
    out += struct.pack("<i", n)
    for k in range(n):
        out += struct.pack("<18f", v[k], gas[k], brake[k], 0.0, radius[k], half_l[k], half_r[k], 0.0,
                           1.0 if turn[k] >= 0 else -1.0, nrm[k, 0], nrm[k, 1], nrm[k, 2], seg[k],
                           fwd[k, 0], fwd[k, 1], fwd[k, 2], 0.0, fwd[k, 1])
    # spatial grid: every cell lists its 10 nearest points (count + indices, sorted by distance), as Kunos write it
    if grid is None:
        grid, start = nearest_grid(P_scene), 0
    W, H, near = grid
    mn, mx, W_, H_ = _bounds(P)
    if (W, H) != (W_, H_):
        raise ValueError("the AI grid belongs to another line: %s cells, the line needs %s" % ((W, H), (W_, H_)))
    out += struct.pack("<i3f3fifi", 1, mx[0], 0.0, mx[1], mn[0], 0.0, mn[1], NEAR, CELL, W)
    size = len(out)
    with open(path, "wb") as f:
        f.write(out)
        for i in range(W):
            col = np.empty((H, 1 + NEAR), "<i4")
            col[:, 0] = NEAR
            col[:, 1:] = (near[i * H:(i + 1) * H] - start) % n
            f.write(struct.pack("<i", H))
            f.write(col.tobytes())
            size += 4 + col.nbytes
    return size


def read_ai(path):
    """(points (n, 3) AC, extras (n, 18)) - for checks"""
    b = open(path, "rb").read()
    v, n, _, _ = struct.unpack_from("<4i", b, 0)
    P = np.array([struct.unpack_from("<4fi", b, 16 + 20 * k)[:3] for k in range(n)])
    off = 16 + 20 * n
    ec = struct.unpack_from("<i", b, off)[0]
    E = np.array([struct.unpack_from("<18f", b, off + 4 + 72 * k) for k in range(ec)])
    return P, E


def write_map(layout_dir, P_scene, extra_lines=(), max_px=1600, margin=20.0, line_px=None, S=None, touge=(), water=None):
    """map.png + data/map.ini: the loop (white), every street by its class, the touge (orange), lakes and streams (blue).
    With streets given the map covers all of them, not only the loop"""
    from PIL import Image, ImageDraw
    P = to_ac(P_scene)
    ALL = [P] + [to_ac(np.c_[L, np.zeros(len(L))]) for L in (extra_lines if S is not None else ())]
    A = np.vstack(ALL)
    x0, x1 = A[:, 0].min() - margin, A[:, 0].max() + margin
    z0, z1 = A[:, 2].min() - margin, A[:, 2].max() + margin
    scale = max(x1 - x0, z1 - z0) / max_px
    W, H = int(math.ceil((x1 - x0) / scale)), int(math.ceil((z1 - z0) / scale))
    ss = 2 if S is not None else 3                             # supersampled, then reduced (smooth edges)
    im = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def px(Q):
        return [((q[0] - x0) / scale * ss, (q[2] - z0) / scale * ss) for q in Q]
    flat = lambda L: to_ac(np.c_[L, np.zeros(len(L))])                                    # noqa: E731
    if water is not None:
        for lk in water["lakes"]:
            d.polygon(px(flat(lk.outer)), fill=(176, 92, 60, 190) if lk.mud else (70, 140, 215, 200))
            for r in lk.inner:
                d.polygon(px(flat(r)), fill=(0, 0, 0, 0))
        for st in water["streams"]:
            d.line(px(flat(st["C"])), fill=(70, 140, 215, 170), width=max(1, int(round((2.0 if st["sz"][:, 0].mean() > 1.9 else 1.0) * ss / 2))))
    if S is not None:
        for w in sorted(S["ways"], key=lambda w: w["prio"]):
            c, t = {"service": ((255, 255, 255, 80), 1.0), "cycleway": ((255, 255, 255, 50), 0.5)}.get(w["cls"], ((255, 255, 255, 140), 1.6))
            if w["prio"] >= 5:
                c, t = (255, 255, 255, 205), 2.6
            if len(w["P"]) > 1:
                d.line(px(flat(w["P"])), fill=c, width=max(1, int(round(t * ss))), joint="curve")
    else:
        for L in extra_lines:                                  # streets: thin, half transparent
            d.line(px(flat(L)), fill=(255, 255, 255, 90), width=max(1, ss))
    for L in touge:
        d.line(px(flat(L)), fill=(255, 150, 40, 255), width=int(3.4 * ss), joint="curve")
    lw = int((line_px or (4.5 if S is not None else 6)) * ss)
    pts = px(P) + px(P[:1])
    d.line(pts, fill=(255, 255, 255, 255), width=lw, joint="curve")
    im = im.resize((W, H), Image.LANCZOS)
    im.save(os.path.join(layout_dir, "map.png"))
    os.makedirs(os.path.join(layout_dir, "data"), exist_ok=True)
    with open(os.path.join(layout_dir, "data", "map.ini"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write("[PARAMETERS]\nWIDTH=%.2f\nHEIGHT=%.2f\nMARGIN=%d\nSCALE_FACTOR=%.6f\nMAX_SIZE=%d\nX_OFFSET=%.3f\n"
                "Z_OFFSET=%.3f\nDRAWING_SIZE=10\n" % (W, H, int(margin), scale, max_px, -x0, -z0))
    return W, H


def offset_line(x, y, nx, ny, off):
    """the line `off` m to the left (+) / right (-) of the centre line"""
    return x + nx * off, y + ny * off
