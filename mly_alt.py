"""
mly_alt.py - street heights from Mapillary photo GPS altitudes (CC BY-SA 4.0), for the open-world town streets.

The 30 m radar elevation data misses town hills: Ajka, Csingeri ut up to Csikolegelo climbs 23 m in Street View, the
data has it 8.6 m too low on the slope. The phone / car GPS altitude stored with every Mapillary photo is off by a
constant per photo sequence (1-45 m, the receiver's datum), but its SHAPE follows the road within ~1 m (checked on
Csingeri ut against Street View: SD 0.8-1.0 m after removing each sequence's offset).

  fetch(bbox)                 every image (position, GPS altitude, sequence, time) in the box, cached
  calibrated(images, ...)     each sequence (cut into <= 1.5 km pieces) shifted onto a reference height:
                              the loop road profile where the sequence drives on it (checked against Street View),
                              else the median of the elevation data along it
Token from mapillary_token.txt, never printed. Attribution: "(c) Mapillary contributors, CC BY-SA".
"""
import os
import json
import math

import numpy as np

import trackcfg
import mapillary as M

CACHE = trackcfg.CACHE
TILE = 0.008            # degrees per request (the API caps results per call)


def fetch(bbox, log=print):
    fp = os.path.join(CACHE, "mly_alt.json")
    if os.path.exists(fp):
        return json.load(open(fp, encoding="utf-8"))
    if bbox is None:
        return []
    w, s, e, n = bbox
    out = {}
    xs = np.arange(w, e, TILE)
    ys = np.arange(s, n, TILE)
    k = 0
    for x0 in xs:
        for y0 in ys:
            k += 1
            box = "%.5f,%.5f,%.5f,%.5f" % (x0, y0, min(x0 + TILE, e), min(y0 + TILE, n))
            try:
                r = M._get("/images", {"bbox": box, "fields": "id,geometry,altitude,sequence,captured_at", "limit": 2000})
            except Exception as ex:  # noqa
                log("mapillary altitude tile %d failed: %s" % (k, ex))
                continue
            for im in r.get("data", []):
                if im.get("altitude") is None or not im.get("geometry"):
                    continue
                lo, la = im["geometry"]["coordinates"][:2]
                out[im["id"]] = (round(lo, 7), round(la, 7), round(float(im["altitude"]), 2), im.get("sequence"),
                                 im.get("captured_at"))
            if k % 20 == 0:
                log("mapillary altitude: tile %d / %d, %d images" % (k, len(xs) * len(ys), len(out)))
    res = [[*v] for v in out.values()]
    json.dump(res, open(fp, "w", encoding="utf-8"))
    log("mapillary altitude: %d images" % len(res))
    return res


def calibrated(images, to_local, dem_at, loop_z=None, piece_m=1500.0, log=print):
    """-> (P (n, 2) local, z (n,) absolute metres) of the photos whose sequence could be put on a datum.
    dem_at(P) -> elevation data heights; loop_z(P) -> (height of the loop road profile, distance to it)"""
    if not images:
        return np.zeros((0, 2)), np.zeros(0)
    seqs = {}
    for lo, la, alt, sq, t in images:
        seqs.setdefault(sq, []).append((t or 0, lo, la, alt))
    pieces = []                                       # (Q, z, dem, offset or None, how)
    n_loop = n_dem = n_drop = n_chain = n_stuck = n_stuck_pts = n_noisy = 0
    for sq, L in seqs.items():
        L.sort()
        lo = np.array([q[1] for q in L]); la = np.array([q[2] for q in L]); alt = np.array([q[3] for q in L])
        X, Y = to_local(lo, la)
        P = np.c_[X, Y]
        if len(P) < 8:
            continue
        # pieces of at most piece_m along the sequence (receivers drift slowly)
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        # a jump > 60 m between photos: a new drive in the same sequence
        cut = np.r_[0, np.nonzero(np.diff(s) > 60.0)[0] + 1, len(P)]
        for a, b in zip(cut[:-1], cut[1:]):
            idx = np.arange(a, b)
            if len(idx) < 8:
                continue
            sp = s[idx] - s[idx[0]]
            for p0 in np.arange(0, sp[-1] + 1e-6, piece_m):
                sel = idx[(sp >= p0) & (sp < p0 + piece_m)]
                if len(sel) < 8:
                    continue
                Q, z = P[sel], alt[sel]
                # a stuck altitude (4+ photos in a row with the very same value: the receiver froze its height)
                # carries no shape - on Sport utca 34 photos at one value pinned the street 7 m below Street View
                zr_ = np.round(z, 2)
                rid_ = np.cumsum(np.r_[True, zr_[1:] != zr_[:-1]])
                free_ = np.bincount(rid_)[rid_] < 4
                if free_.sum() < 8:
                    n_stuck += 1
                    continue
                if not free_.all():
                    n_stuck_pts += int((~free_).sum())
                    Q, z, sel = Q[free_], z[free_], sel[free_]
                # a jittery receiver (heights jumping metres from photo to photo along a flat street) makes bumps
                zm0 = np.array([np.median(z[max(0, i - 4):i + 5]) for i in range(len(z))])
                r0 = z - zm0
                if float(np.sqrt(np.mean(r0[np.abs(r0) < 2.5] ** 2))) > 0.8:
                    n_noisy += 1
                    continue
                d_ = dem_at(Q)
                off = None
                if loop_z is not None:
                    zl, dl = loop_z(Q)
                    on = dl < 4.0
                    if on.sum() >= 10:
                        off = float(np.median(z[on] - zl[on]))
                        n_loop += 1
                # the sequence must follow its own smooth trend: drop points > 2.5 m off a running median
                zm = np.array([np.median(z[max(0, i - 4):i + 5]) for i in range(len(z))])
                ok = np.abs(z - zm) < 2.5
                if ok.sum() < 8:
                    continue
                pieces.append([Q[ok], z[ok], d_[ok], off, s[sel][-1] - s[sel][0]])
    # chain the datum through the street network: a piece that drives where already calibrated photos are (within
    # 5 m, >= 10 photos) takes its offset from them - so the whole town hangs on the loop road profile
    CELL = 5.0

    def grid_of(items):
        g = {}
        for Q, zc in items:
            for (px, py), zz in zip(Q, zc):
                g.setdefault((int(px // CELL), int(py // CELL)), []).append(zz)
        return {k: float(np.median(v)) for k, v in g.items()}
    for _ in range(6):
        done = [(pc[0], pc[1] - pc[3]) for pc in pieces if pc[3] is not None]
        if not done:
            break
        G = grid_of(done)
        changed = 0
        for pc in pieces:
            if pc[3] is not None:
                continue
            diffs = [z - G[(int(px // CELL), int(py // CELL))] for (px, py), z in zip(pc[0], pc[1])
                     if (int(px // CELL), int(py // CELL)) in G]
            if len(diffs) >= 10:
                pc[3] = float(np.median(diffs))
                n_chain += 1
                changed += 1
        if not changed:
            break
    Ps, Zs = [], []
    for Q, z, d_, off, span in pieces:
        if off is None:
            if span < 300.0:
                n_drop += 1
                continue                                # too short to average the elevation data's errors out
            off = float(np.median(z - d_))
            n_dem += 1
        zc = z - off
        ok = np.abs(zc - d_) < 15.0                     # GPS spikes
        Ps.append(Q[ok]); Zs.append(zc[ok])
    if not Ps:
        return np.zeros((0, 2)), np.zeros(0)
    P, Z = np.vstack(Ps), np.concatenate(Zs)
    log("mapillary altitude: %d photo heights (sequence pieces: %d on the loop profile, %d chained from those, %d on "
        "the elevation data median, %d too short; dropped: %d stuck, %d jittery pieces, %d photos in stuck runs)" % (
            len(P), n_loop, n_chain, n_dem, n_drop, n_stuck, n_noisy, n_stuck_pts))
    return P, Z
