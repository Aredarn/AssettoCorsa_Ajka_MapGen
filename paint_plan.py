"""
paint_plan.py (v103) - which roads have painted lines, and which are worn. The user, 2026-12-22: "surfaces too good in places, painted lines where reality has none,
mostly on back roads". Every residential and minor road wide enough for two cars had a broken centre line.

  level(w)        a street way of the map: 0 no lines, 1 a broken centre line only, 2 centre line and edge lines
  level_line(P, refs)   the same along the loop road
  worn(w)         an old surface
What counts, in this order: OSM lane_markings; what the cached Mapillary photos show along the numbered roads (their detections: dashed / solid lines); the road's
number: up to 3 digits both, 4 digits the centre line only, 5 digits none; streets and minor roads without a number none (OSM here: 56 km tagged "no", 2 km "yes").

  python paint_plan.py    offline, once: cache_shared/paint.json {"ways": {id: level}, "pts": [[x, y, level], ...]}   (c) Mapillary contributors, CC BY-SA 4.0
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "cache_shared", "paint.json")
_D = None


def _load():
    global _D
    if _D is None:
        d = json.load(open(FILE, encoding="utf-8")) if os.path.exists(FILE) else {}
        _D = ({int(k): int(v) for k, v in d.get("ways", {}).items()}, np.asarray(d.get("pts", []), float).reshape(-1, 3))
    return _D


def on():
    import mainroads as MR
    return MR.on()


def _by_ref(ref, cls="tertiary"):
    n = sum(c.isdigit() for c in str(ref or "").split(";")[0].split(",")[0])
    if n:
        return 2 if n <= 3 else 1 if n == 4 else 0
    c = cls.replace("_link", "")
    return 2 if c in ("motorway", "trunk", "primary") else 1 if c in ("secondary", "tertiary") else 0


def level(w):
    t = str(w.get("paint") or "")
    if w.get("ring") or w.get("dual"):
        return 2
    if t == "no":
        return 0
    v = _load()[0].get(int(w.get("id") or 0))
    if v is None:
        v = _by_ref(w.get("ref"), w["cls"])
        if v == 0 and not w.get("ref") and w["cls"] in ("residential", "unclassified") and int(w.get("lanes_t") or 0) >= 2:
            v = 1                                      # OSM says two lanes: somebody saw a line there
        if w["cls"].endswith("_link") and v:
            v = 2
    c = w["cls"].replace("_link", "")
    n = max(int(w.get("lanes_t") or 0), int(w.get("lanes") or 0))
    if n >= 3 or c in ("motorway", "trunk", "primary"):    # (8229 past the arena, four lanes, new: its photos are from before the paint)
        v = 2
    elif c == "secondary" and n == 2 and str(w.get("smooth") or "") in ("excellent", "good"):
        v = max(v, 1)
    return max(v, 1) if t == "yes" else v


def level_line(P, refs):
    """per point of the loop road"""
    P = np.asarray(P, float)
    out = np.array([_by_ref(r, "tertiary") for r in refs])
    pts = _load()[1]
    if len(pts):
        c = 60.0
        G = {}
        for k, (x, y, _) in enumerate(pts):
            G.setdefault((int(x // c), int(y // c)), []).append(k)
        for n in range(0, len(P), 5):
            i, j = int(P[n, 0] // c), int(P[n, 1] // c)
            ks = [k for a in (-1, 0, 1) for b in (-1, 0, 1) for k in G.get((i + a, j + b), ())]
            if ks and out[n] < 2:                      # (a road of up to three digits has its lines; the photos near it may be a side road's)
                d = np.hypot(*(pts[ks, :2] - P[n]).T)
                if d.min() < 40.0:
                    q = pts[ks][d < d.min() + 1.0, 2]
                    # (another road's photos at a junction: only where the neighbours agree, see the smoothing in the caller)
                    out[n:n + 5] = int(np.median(q))
    return out


def worn(w):
    if w.get("ring") or w.get("dual"):
        return False
    s = str(w.get("smooth") or "")
    if s in ("bad", "very_bad", "horrible", "very_horrible"):
        return True
    if s in ("excellent", "good"):
        return False
    return level(w) == 0 or s == "intermediate"


# ------------------------------------------------------------------------------------------------ offline
def region(k):
    import sys
    sys.path[:0] = [HERE, os.path.join(HERE, "vendor")]
    out, sys.stdout = sys.stdout, sys.stderr
    import mly_open as MO
    from pyproj import Transformer
    T = Transformer.from_crs(4326, 32633, always_xy=True)
    det = json.load(open(MO.DET_CACHE, encoding="utf-8"))
    H = json.load(open(os.path.join(MO.CACHE, "mly_open_guardrail_hits.json"), encoding="utf-8"))
    ways = MO.load_ways()
    ws = {w["id"]: w for w in ways}
    ch = MO.chains(ways)
    R = {}
    for p in H["picks"]:
        ci, ref, ps, iid = p[:4]
        v = det.get(iid)
        if v and ci < len(ch):
            S = {q[0] for q in v}
            if "construction--flat--road" in S:
                R.setdefault(ci, []).append((float(ps), "marking--continuous--dashed" in S, "marking--continuous--solid" in S))
    W, pts = {}, []
    for ci, L in R.items():
        a = np.array(sorted(L), float)
        P = MO.xy(ch[ci][2])
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        g = np.arange(25.0, s[-1], 50.0)
        lv = np.full(len(g), -1)
        for n, t in enumerate(g):
            m = np.abs(a[:, 0] - t) < 350.0
            if m.sum() >= 6:
                da, so = a[m, 1].mean(), a[m, 2].mean()
                lv[n] = 0 if (a[m, 1] + a[m, 2] > 0).mean() < 0.22 else 2 if so >= 0.4 else 1
        if not (lv >= 0).any():
            continue
        X = np.c_[np.interp(g, s, P[:, 0]), np.interp(g, s, P[:, 1])]
        ll = MO.lonlat(X)
        x, y = T.transform(ll[:, 0], ll[:, 1])
        pts += [[round(float(u) - 689700.0, 1), round(float(v) - 5220500.0, 1), int(l_)] for u, v, l_ in zip(x, y, lv) if l_ >= 0]
        for wid in ch[ci][1]:                          # each way: what most of the points on it say
            q = MO.xy(ws[wid]["geom"])
            d = np.array([np.hypot(*(q - p).T).min() for p in X])
            s0 = [int(np.hypot(*(P - q[e]).T).argmin()) for e in (0, -1)]
            lo, hi = sorted((s[s0[0]], s[s0[1]]))
            m = (g >= lo - 25) & (g <= hi + 25) & (lv >= 0)
            if m.any():
                W[wid] = int(np.round(np.median(lv[m])))
    sys.stdout = out
    print(json.dumps(dict(ways=W, pts=pts)))


def main():
    import subprocess
    import sys
    W, pts = {}, []
    for k in ("ajka", "ajka_ext", "bakony2", "papa", "veszprem", "bal_west", "bal_mid", "bal_fured", "bal_almadi"):
        if not os.path.exists(os.path.join(HERE, "cache_" + k, "mly_open_guardrail_hits.json")):
            continue
        r = subprocess.run([sys.executable, "-X", "utf8", __file__, "region", k], env=dict(os.environ, TRACK=k), capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
        if r.returncode:
            print(k, "failed:", r.stderr[-500:])
            continue
        d = json.loads(r.stdout.strip().splitlines()[-1])
        W.update(d["ways"])
        pts += d["pts"]
        c = [sum(v == q for v in d["ways"].values()) for q in (0, 1, 2)]
        print("%-10s ways: none %d, centre line %d, all lines %d" % (k, *c))
    with open(FILE + ".tmp", "w") as o_:
        json.dump(dict(ways=W, pts=pts, src="Mapillary contributors, CC BY-SA 4.0"), o_)
    os.replace(FILE + ".tmp", FILE)


if __name__ == "__main__":
    import sys
    region(sys.argv[2]) if len(sys.argv) > 2 else main()
