"""
rails.py (v103) - where guard rails stand. The user, 2026-12-22: "missing in many places where they should be". Two causes: the measured runs of three regions lay in a
file the build did not read, and where there was a measured list the rules (banks, bends) were left out altogether.

  python rails.py                 offline, once: cache_shared/rails.json  {"runs": [[ax, ay, bx, by, 'bal'|'jobb', metres], ...], "none": [[x, y], ...]}
                                  runs: seen in Street View / Mapillary photos; none: at least two photos that show no rail (Mapillary contributors, CC BY-SA 4.0)
  build(B, S)                     in a build: the measured runs, then banks, bridge ends and bends where no photo says otherwise
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "cache_shared", "rails.json")
MAIN = ("motorway", "trunk", "primary", "secondary", "tertiary")
_D = None


def load():
    global _D
    if _D is None:
        _D = json.load(open(FILE, encoding="utf-8")) if os.path.exists(FILE) else dict(runs=[], none=[])
        _D["none"] = np.asarray(_D["none"], float).reshape(-1, 2)
    return _D


class _Near:
    """is a point within r of any stored point (r fixed)"""

    def __init__(self, r):
        self.r, self.c = r, {}

    def add(self, P):
        for x, y in np.asarray(P, float)[:, :2]:
            self.c.setdefault((int(x // self.r), int(y // self.r)), []).append((x, y))

    def hit(self, P):
        o = np.zeros(len(P), bool)
        for k, (x, y) in enumerate(np.asarray(P, float)[:, :2]):
            i, j = int(x // self.r), int(y // self.r)
            o[k] = any((x - a) ** 2 + (y - b) ** 2 < self.r ** 2 for u in (-1, 0, 1) for v in (-1, 0, 1) for a, b in self.c.get((i + u, j + v), ()))
        return o


def _grow(w, n):
    return np.convolve(w.astype(float), np.ones(2 * n + 1), "same")[:len(w)] > 0 if len(w) > 2 * n + 1 else np.full(len(w), w.any())


def _close(w, n):
    """gaps of up to n samples between two runs closed"""
    h = np.nonzero(w)[0]
    for a, b in zip(h[:-1], h[1:]):
        if b - a <= n:
            w[a:b] = True
    return w


def build(B, S, log=print):
    import dual as DU
    import road_heights as RH
    import streets as ST
    import touge as TG
    D = load()
    put = _Near(5.0)
    B.rails_put = []
    ways = S["ways"]
    lo, hi = np.array([S["sx"].min(), S["sy"].min()]) - 30, np.array([S["sx"].max(), S["sy"].max()]) + 30
    # ---- measured
    cx = np.c_[B.cx, B.cy]
    segs, n_loop, m_loop = [], 0, 0.0
    step = B.c["step"]
    for ax, ay, bx, by, side, m in D["runs"]:
        a, b = np.array([ax, ay]), np.array([bx, by])
        if ((a < lo) | (a > hi)).any() and ((b < lo) | (b > hi)).any():
            continue
        ia, ib = (int(((cx - p) ** 2).sum(1).argmin()) for p in (a, b))
        if np.hypot(*(cx[ia] - a)) < 8.0 and np.hypot(*(cx[ib] - b)) < 8.0:           # on the loop road
            f = (ib - ia) % B.N
            if min(f, B.N - f) * step < 1.5 * m + 60.0:
                sd = 1.0 if side == "bal" else -1.0
                if f > B.N - f:
                    ia, ib, sd = ib, ia, -sd
                done = getattr(B, "survey_rails", [])
                if not any(q[2] == sd and ((ia - q[0]) % B.N) <= (q[1] - q[0]) % B.N for q in done):
                    m_loop += B.guardrail(ia, ib, sd) or 0.0
                    B.survey_rails = done + [(ia, ib, sd)]
                    n_loop += 1
            continue
        segs.append((a, b, side))
    ST.survey_guardrails(B, S, segs)
    for Q in B.rails_put:
        put.add(Q)
    # ---- rules
    none = _Near(22.0)
    none.add(D["none"])
    decks = [(np.asarray(d["P"], float), d) for d in S.get("decks") or ()]
    ends = np.array([p for P, d in decks for p in (P[0], P[-1])]).reshape(-1, 2)
    tot = dict(bank=0.0, bend=0.0, bridge=0.0)
    n_no = 0
    for n, w in enumerate(ways):
        if w["cls"] not in MAIN + ("unclassified",) or len(w["P"]) < 3 or w.get("ring") or w.get("gravel") or w["w"] < 4.6:
            continue
        rural = bool(w.get("rural"))
        P = np.asarray(w["P"], float)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        if L[-1] < 12.0:
            continue
        s = np.arange(0.0, L[-1], 2.0)
        C = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
        if len(C) < 6:
            continue
        main = w["cls"] in MAIN
        big = w["cls"] in MAIN[:4]
        tng, nrm = ST._frame(C)
        ang = np.unwrap(np.arctan2(tng[:, 1], tng[:, 0]))
        curv = np.convolve(np.gradient(ang) / 2.0, np.ones(5) / 5, mode="same")
        half = w["w"] / 2
        zr = np.array([B.ground(float(q[0]), float(q[1])) for q in C])
        dz = RH.dz_way(w.get("id"), C)[0] if main else np.zeros(len(C))
        at_deck = np.zeros(len(C), bool)
        if len(ends) and main:
            e = ends[((ends > C.min(0) - 30) & (ends < C.max(0) + 30)).all(1)]
            for p in e:
                k = np.hypot(*(C - p).T)
                if k.min() < 3.0:
                    j = int(k.argmin())
                    at_deck |= np.abs(s - s[j]) < (26.0 if big else 14.0)
        seen_none = none.hit(C) if len(D["none"]) else np.zeros(len(C), bool)
        for side in (1.0, -1.0):
            g4, g8 = (np.array([B.ground(float(q[0]), float(q[1])) for q in C + nrm * side * (half + o)]) for o in (4.0, 9.0))
            d4, d8 = zr - g4, zr - g8
            bank = ((d4 > 1.6) | (d8 > 2.8)) if rural or big else (d8 > 3.2)
            if main:
                bank |= (dz > 2.0) & (d8 > 0.8)
            out = -side * curv
            bend = rural & ((out > 1.0 / 130.0) | (big & (out > 1.0 / 240.0) & (d8 > 0.6)))
            hard = at_deck | (d8 > 3.5) | (dz > 3.0)                              # (a photo from before the rail, or looking the other way: a high bank keeps it)
            no = seen_none & ~hard
            n_no += int(((bank | bend) & no).sum())
            want = (bank | bend | at_deck) & (~no)
            want = _grow(_close(want, 14), 4)
            i = 0
            while i < len(want):
                if not want[i]:
                    i += 1
                    continue
                j = i
                while j + 1 < len(want) and want[j + 1]:
                    j += 1
                if (j - i) * 2.0 >= (24.0 if not at_deck[i:j + 1].any() else 10.0):
                    Q = C[i:j + 1] + nrm[i:j + 1] * side * (half + 0.9)
                    clear = np.array([B.sidx.edge_dist(float(q[0]), float(q[1])) > 0.5 for q in Q]) & ~put.hit(Q)
                    zq = None
                    if w.get("dual"):
                        clear &= ~ST.in_median(S, Q)
                        zq = DU.road_z(B, Q)
                    u = 0
                    while u < len(Q):
                        if not clear[u]:
                            u += 1
                            continue
                        v = u
                        while v + 1 < len(Q) and clear[v + 1]:
                            v += 1
                        if (v - u) * 2.0 >= 8.0:
                            m = TG._rail(B, S, Q[u:v + 1], nrm[i + u:i + v + 1] * side, None if zq is None else zq[u:v + 1])
                            a, b = i + u, i + v + 1
                            tot["bridge" if at_deck[a:b].mean() > 0.5 else "bank" if bank[a:b].mean() >= bend[a:b].mean() else "bend"] += m
                            put.add(Q[u:v + 1])
                        u = v + 1
                i = j + 1
    B.notes["rails_loop_measured_m"] = int(m_loop)
    log("[track] guard rails: measured %d m on the streets (%d runs) and %d m on the loop (%d); by rule: banks %d m, bends %d m, bridge ends %d m; %d m left out where photos show none" % (
        B.notes.get("survey_guardrail_m", 0), B.notes.get("survey_guardrail_runs", 0), m_loop, n_loop, tot["bank"], tot["bend"], tot["bridge"], 2 * n_no))


# ------------------------------------------------------------------------------------------------ offline
def main():
    import subprocess
    import sys
    runs, none = [], []
    for k in ("ajka", "ajka_ext", "bakony2", "papa", "veszprem", "bal_west", "bal_mid", "bal_fured", "bal_almadi"):
        if not os.path.exists(os.path.join(HERE, "cache_" + k, "mly_open_guardrail_hits.json")):
            continue
        r = subprocess.run([sys.executable, "-X", "utf8", __file__, "region", k], env=dict(os.environ, TRACK=k), capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
        if r.returncode:
            print(k, "failed:", r.stderr[-600:])
            continue
        d = json.loads(r.stdout.strip().splitlines()[-1])
        new = 0
        for q in d["runs"]:                            # (the regions' lists overlap)
            if not any(q[4] == o[4] and np.hypot(q[0] - o[0], q[1] - o[1]) < 25 and np.hypot(q[2] - o[2], q[3] - o[3]) < 25 for o in runs):
                runs.append(q)
                new += 1
        none += d["none"]
        print(k, "runs", len(d["runs"]), "new", new, "places without a rail", len(d["none"]))
    none = np.unique(np.round(np.array(none, float).reshape(-1, 2)), axis=0).tolist()
    with open(FILE + ".tmp", "w") as o_:
        json.dump(dict(runs=runs, none=none, src="Mapillary contributors, CC BY-SA 4.0; Street View looked at for the ajka list"), o_)
    os.replace(FILE + ".tmp", FILE)
    print("rails.json: %d runs, %.1f km, %d places without" % (len(runs), sum(q[5] for q in runs) / 1000, len(none)))


def region(k):
    import sys
    sys.path[:0] = [HERE, os.path.join(HERE, "vendor")]
    out = sys.stdout
    sys.stdout = sys.stderr
    import mly_open as MO
    from pyproj import Transformer
    T = Transformer.from_crs(4326, 32633, always_xy=True)
    C = os.path.join(HERE, "cache_" + k)
    loc = lambda lo, la: (lambda v: [round(float(v[0]) - 689700.0, 1), round(float(v[1]) - 5220500.0, 1)])(T.transform(lo, la))      # noqa: E731
    L = []
    for f, few in (("mly_open_guardrails_visual.json", True), ("mly_open_guardrails.json", False)):
        if not os.path.exists(os.path.join(C, f)):
            continue
        for g in json.load(open(os.path.join(C, f), encoding="utf-8")):
            if not few and g.get("n_photos", 0) < 2 and g.get("len", 0) < 60:
                continue
            if not few and L and g["ref"] in {q[6] for q in L if len(q) > 6 and q[7]}:
                continue                               # (this road was gone through by eye: that list counts)
            a, b = loc(g["start"][1], g["start"][0]), loc(g["end"][1], g["end"][0])
            for s in (("bal", "jobb") if g["side"] in ("both", "bal+jobb", "mindket") else (g["side"],)):
                L.append([*a, *b, s, float(g.get("len", 0)), g["ref"], few])
    H = json.load(open(os.path.join(C, "mly_open_guardrail_hits.json"), encoding="utf-8"))
    hit = {(h[0], h[4]) for h in H["hits"]}
    ch = MO.chains(MO.load_ways())
    det = json.load(open(MO.DET_CACHE, encoding="utf-8"))
    N, pts = [], {}
    for p in H["picks"]:
        ci, ref, ps, iid = p[:4]
        if ci < len(ch) and det.get(iid) is not None:
            pts.setdefault(ci, []).append((float(ps), (ci, iid) in hit))
    for ci, Q in pts.items():
        P = MO.xy(ch[ci][2])
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        q = np.array(sorted(Q))
        for t in np.arange(0, s[-1], 20.0):
            m = np.abs(q[:, 0] - t) < 22
            if m.sum() >= 2 and not q[m, 1].any():
                ll = MO.lonlat(np.array([[np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])]]))[0]
                N.append(loc(ll[0], ll[1]))
    sys.stdout = out
    print(json.dumps(dict(runs=[q[:6] for q in L], none=N)))


if __name__ == "__main__":
    import sys
    region(sys.argv[2]) if len(sys.argv) > 2 else main()
