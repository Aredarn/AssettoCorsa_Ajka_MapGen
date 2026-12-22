"""
road_clear.py - v98: nothing green in the carriageway. The last step before the .kn5 is written, on the finished meshes,
whatever module made them (v97: 1080 m2 of ground 3 cm and more above the asphalt, 660 bushes and 170 trees on it).

  clear(records, log): ground that pokes through a road surface is lowered under it, sprites (PLANT / TREE / TREEF)
  standing on a carriageway go, with their invisible trunk colliders
"""
import re

import numpy as np

import seam_fit as SF

G = 0.5               # m: raster cell
K = 1 << 20
UNDER = 0.05          # m: the ground ends up this far under the road
HIGH = 1.3            # m: ground higher than this over a road is a bank over an underpass, not a poke
REACH = 0.25          # m of a plant's foot on the carriageway that makes it go


def _key(P):
    return (np.floor(P[:, 0] / G).astype(np.int64) + K // 2) * K + np.floor(P[:, 1] / G).astype(np.int64) + K // 2


def _tops(P):
    k = _key(P)
    o = np.lexsort((P[:, 2], k))
    k = k[o]
    last = np.r_[k[1:] != k[:-1], True]
    return k[last], P[o][last, 2]


def _look(keys, k):
    if not len(keys):
        return np.zeros(len(k), bool), np.zeros(len(k), np.int64)
    p = np.searchsorted(keys, k)
    p[p == len(keys)] = 0
    return keys[p] == k, p


def _head(r):
    m = re.match(r"^\d*([A-Za-z]+)", str(r.get("name", "")))
    return m.group(1).upper() if m else ""


def roads(records):
    """(cell keys sorted, height, inside: all 8 neighbours are road too)"""
    Ks, Zs = [], []
    for r in records:
        if _head(r) != "ROAD" or not len(r["F"]):
            continue
        F, fm = SF._tri(r)
        if fm is not None:
            F = F[[r["mats"][int(m)] != "tree_collision" for m in fm]] if "tree_collision" in r["mats"] else F
        elif r["mats"][0] == "tree_collision":
            continue
        V = np.asarray(r["V"], float)
        for s in range(0, len(F), 60000):
            a, b = _tops(SF._sample(V[F[s:s + 60000]], 0.4))
            Ks.append(a)
            Zs.append(b)
    if not Ks:
        return None
    k, z = np.concatenate(Ks), np.concatenate(Zs)
    o = np.lexsort((z, k))
    k, z = k[o], z[o]
    last = np.r_[k[1:] != k[:-1], True]
    k, z = k[last], z[last]
    ins = np.ones(len(k), bool)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            if a or b:
                ins &= _look(k, k + a * K + b)[0]
    return k, z, ins


def _pokes(records, net, coarse):
    """per ground vertex place (rounded to 1 cm): how far to lower it; area poking through"""
    k, z, ins = net
    drop, cells = {}, []
    for r in records:
        if not any(str(m).startswith("terrain") for m in r["mats"]) or "FAR" in str(r["name"]) or not len(r["F"]):
            continue
        F, _ = SF._tri(r)
        V = np.asarray(r["V"], float)
        C = V[F].mean(1)
        big = np.ptp(V[F][:, :, :2], axis=1).max(1) > 12.0
        F = F[SF._within(C, coarse) | big]
        for s in range(0, len(F), 4000):
            f = F[s:s + 4000]
            T = V[f]
            e = np.max([np.linalg.norm(T[:, a, :2] - T[:, b, :2], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], axis=0)
            n = np.clip(np.ceil(e / 0.4), 1, 60).astype(int)
            for q in np.unique(n):
                t, ft = T[n == q], f[n == q]
                i, j = np.meshgrid(np.arange(q + 1), np.arange(q + 1))
                w = i + j <= q
                a, b = i[w] / q, j[w] / q
                c = 1 - a - b
                P = (t[:, None, 0] * a[None, :, None] + t[:, None, 1] * b[None, :, None] + t[:, None, 2] * c[None, :, None])
                m = P.shape[1]
                P = P.reshape(-1, 3)
                h, p = _look(k, _key(P))
                d = P[:, 2] - z[p]
                bad = h & ins[p] & (d > 0.0) & (d < HIGH)
                if not bad.any():
                    continue
                cells.append(np.unique(k[p[bad & (d > 0.03)]]))
                over = np.where(bad, d, 0.0).reshape(-1, m).max(1)
                for g in np.nonzero(over > 0)[0]:
                    for v in ft[g]:
                        u = (round(V[v, 0] * 100), round(V[v, 1] * 100))
                        drop[u] = max(drop.get(u, 0.0), float(over[g]) + UNDER)
    area = len(np.unique(np.concatenate(cells))) * G * G if cells else 0.0
    return drop, area


def _centres(T):
    return (T[:, :, :2].min(1) + T[:, :, :2].max(1)) / 2


def clear(records, log=print):
    net = roads(records)
    if net is None:
        return
    k, z, ins = net
    coarse = SF._grow(np.unique(((np.floor((k // K - K // 2) * G / 20.0).astype(np.int64) + K // 2) * K +
                                 np.floor((k % K - K // 2) * G / 20.0).astype(np.int64) + K // 2)))
    first = None
    for turn in range(5):
        drop, area = _pokes(records, net, coarse)
        first = area if first is None else first
        if not drop or turn == 4:
            break
        px = np.array(sorted(drop), np.int64)
        pk = (px[:, 0] + (1 << 30)) * (1 << 31) + px[:, 1] + (1 << 30)
        o = np.argsort(pk)
        pk, dv = pk[o], np.array([drop[tuple(q)] for q in px.tolist()])[o]
        for r in records:
            if not any(str(m).startswith("terrain") for m in r["mats"]) or "FAR" in str(r["name"]):
                continue
            V = np.asarray(r["V"], float)
            vk = (np.round(V[:, 0] * 100).astype(np.int64) + (1 << 30)) * (1 << 31) + np.round(V[:, 1] * 100).astype(np.int64) + (1 << 30)
            h, p = _look(pk, vk)
            if h.any():
                V = V.copy()
                V[h, 2] -= dv[p[h]]
                r["V"] = V
    log("road clear: ground 3 cm or more above a road: %.0f m2 -> %.0f m2" % (first, area))
    # the plants: every sprite is a few crossed planes round one centre
    gone, n = [], {}
    for r in records:
        hd = _head(r)
        if hd not in ("PLANT", "TREE", "TREEF") or not len(r["F"]):
            continue
        F, _ = SF._tri(r)
        T = np.asarray(r["V"], float)[F]
        o = np.argsort(T[:, :, 2], axis=1)
        a = np.take_along_axis(T, o[:, :1, None], 1)[:, 0]
        b = np.take_along_axis(T, o[:, 1:2, None], 1)[:, 0]
        flat = np.abs(a[:, 2] - b[:, 2]) < 0.25
        w = np.hypot(*(a - b)[:, :2].T)
        if hd == "PLANT":
            on = np.zeros(len(a))
            for s in np.linspace(0.1, 0.9, 9):
                x = a + (b - a) * s
                h, p = _look(k, _key(x))
                on += h & ins[p] & (np.abs(x[:, 2] - z[p]) < 2.5)
            bad = flat & (on / 9 * w * 0.8 > REACH)
        else:
            x = (a + b) / 2
            h, p = _look(k, _key(x))
            bad = flat & h & ins[p] & (np.abs(x[:, 2] - z[p]) < 2.5)
        if not bad.any():
            continue
        C = _centres(T)
        bc = np.unique(np.round(C[bad] * 5).astype(np.int64), axis=0)
        bk = np.unique(np.concatenate([(bc[:, 0] + i + (1 << 30)) * (1 << 31) + bc[:, 1] + j + (1 << 30) for i in (-1, 0, 1) for j in (-1, 0, 1)]))
        ck = np.round(C * 5).astype(np.int64)
        out = _look(bk, (ck[:, 0] + (1 << 30)) * (1 << 31) + ck[:, 1] + (1 << 30))[0]
        key = "plants" if hd == "PLANT" else "trees"
        n[key] = n.get(key, 0) + len(bc)
        if hd != "PLANT":
            gone.append(bc / 5.0)
        _keep(r, ~out)
    if gone:                                              # the trunks' colliders
        Q = np.concatenate(gone)
        Q = Q[np.argsort(Q[:, 0])]
        for r in records:
            if _head(r) != "WALL" or "tree_collision" not in r["mats"] or not len(r["F"]):
                continue
            F, _ = SF._tri(r)
            C = np.asarray(r["V"], float)[F].mean(1)[:, :2]
            lo, hi = np.searchsorted(Q[:, 0], C[:, 0] - 0.9), np.searchsorted(Q[:, 0], C[:, 0] + 0.9)
            out = np.zeros(len(C), bool)
            for i in np.nonzero(hi > lo)[0]:
                out[i] = bool((np.hypot(*(Q[lo[i]:hi[i]] - C[i]).T) < 0.9).any())
            if out.any():
                n["colliders"] = n.get("colliders", 0) + int(out.sum())
                _keep(r, ~out)
    log("road clear: taken off the carriageways: " + (", ".join("%s %d" % q for q in n.items()) or "nothing"))


def _keep(r, keep):
    F, fm = SF._tri(r)
    F = F[keep]
    used, inv = np.unique(F, return_inverse=True)
    r["V"], r["UV"], r["F"] = np.asarray(r["V"])[used], np.asarray(r["UV"])[used], inv.reshape(-1, 3)
    if fm is not None:
        r["face_mat"] = np.asarray(fm)[keep]


def write_ref(path, S):
    """v101: what bridges/v101/onroad.py (the check "nothing on a carriageway") needs to know besides the finished meshes: the car
    parks (things may stand on them) and the middle lines of the dual carriageways (their barrier stands there)"""
    import dual as DU
    import streets as ST
    lots = [np.asarray(lt["P"], float) for lt in (S or {}).get("lots") or () if len(lt["P"]) > 2]
    med = [np.asarray(m, float)[:, :2] for m, _ in ST.medians(S)] if S and S.get("ways") else []
    for c in DU.corridors():
        s = np.arange(0.0, c["L"][-1], 1.0)
        med.append(DU._pos(c, s, np.zeros(len(s))))
    ends = [np.asarray(d["P"], float) for d in (S or {}).get("decks") or ()]
    cat = lambda q: np.vstack(q) if q else np.zeros((0, 2))                    # noqa: E731
    np.savez(path, lots=cat(lots), lot_n=np.array([len(q) for q in lots], int), med=cat(med), med_n=np.array([len(q) for q in med], int),
             deck=cat(ends), deck_n=np.array([len(q) for q in ends], int))
