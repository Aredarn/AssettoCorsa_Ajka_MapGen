"""
spots.py - the v100 special starts (hill climbs, 402 m, drift and meeting places) added to a FINISHED merged track folder, or taken out again.
    spots.py on|off|check <track dir>
Nothing is built: each is one more layout (start places, gates) standing on the finished road surface; AI line, map and surfaces are those of the
nearest village start. No CSP script. A place whose road is not in the map is left out and said so. Places: cache_shared/spots.json (spots_make.py).
"""
import glob, json, os, re, shutil, struct, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "bridges")]
import kn5r
N = 12


def _link(a, b):
    os.makedirs(os.path.dirname(b), exist_ok=True)
    os.link(a, b)


def off(D):
    s = {o["slug"] for o in json.load(open(H + "/cache_shared/spots.json", encoding="utf-8"))}
    L = json.load(open(D + "/layouts.json", encoding="utf-8"))
    for k in s & set(L):
        for p in (D + "/layout_%s.kn5" % k, D + "/models_%s.ini" % k):
            if os.path.exists(p): os.remove(p)
        for p in (D + "/" + k, D + "/ui/" + k):
            if os.path.isdir(p): shutil.rmtree(p)
    _json(D + "/layouts.json", [k for k in L if k not in s])


def _json(p, o):
    with open(p + ".new", "w", encoding="utf-8") as h: json.dump(o, h, indent=1, ensure_ascii=False)
    os.replace(p + ".new", p)


def ground(D, boxes):
    """road triangles and solid things (points every ~0.5 m) inside the boxes"""
    R, O = [[] for _ in boxes], [[] for _ in boxes]
    for f in sorted(glob.glob(D + "/*scenery*.kn5")):
        for nm, mt, fl, A, F, lod, rend, bs in kn5r.meshes(f):
            if "FAR" in nm or "SKIRT" in nm: continue
            road = re.match(r"^\d+ROAD", nm) is not None
            if not road and (re.match(r"^\d+GRASS", nm) or mt.startswith("terrain") or mt.startswith("road_") or mt in ("det_paint", "det_patch", "det_pothole", "det_wire", "det_kerb", "det_edge")): continue
            X = None
            for i, (a, b) in enumerate(boxes):
                if X is None: X = kn5r.xyz(A); lo, hi = X[:, :2].min(0), X[:, :2].max(0)
                if (hi < a).any() or (lo > b).any(): continue
                t = X[F]; q = ((t[:, :, :2].max(1) > a) & (t[:, :, :2].min(1) < b)).all(1)
                if q.any(): (R if road else O)[i].append(t[q])
    return [np.vstack(r) if r else np.zeros((0, 3, 3)) for r in R], [np.vstack(o) if o else np.zeros((0, 3, 3)) for o in O]


def height(T, p):
    """height of the uppermost road triangle over p, nan beside the road"""
    a, b, c = T[:, 0, :2], T[:, 1, :2], T[:, 2, :2]
    d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]); d = np.where(np.abs(d) < 1e-9, np.nan, d)
    u = ((p[0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (p[1] - a[:, 1]) * (c[:, 0] - a[:, 0])) / d
    v = ((b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (p[0] - a[:, 0])) / d
    q = (u > -1e-3) & (v > -1e-3) & (u + v < 1.001)
    return float((T[q, 0, 2] + u[q] * (T[q, 1, 2] - T[q, 0, 2]) + v[q] * (T[q, 2, 2] - T[q, 0, 2])).max()) if q.any() else float("nan")


def empty(name, p, z, t):
    """an AC_ object at p facing along t (as build_track's empty_t)"""
    n = np.array([-t[1], t[0]])
    M = np.eye(4); M[:3, 0] = (n[0], n[1], 0); M[:3, 1] = (0, 0, 1); M[:3, 2] = (t[0], t[1], 0); M[:3, 3] = (p[0], p[1], z + 0.1)
    G = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1.0]])
    return name, (G @ M).T.tolist()


def dummies(f):
    """the empties of a layout kn5: name, 4 x 4 rows"""
    b = open(f, "rb").read(); out = []
    for m in re.finditer(rb"AC_[A-Z0-9_]+", b):
        p = m.start(); n = m.end() - p
        if struct.unpack_from("<i", b, p - 8)[0] == 1 and struct.unpack_from("<i", b, p - 4)[0] == n:
            out.append((m.group().decode(), np.frombuffer(b, "<f4", 16, p + n + 5).reshape(4, 4).tolist()))
    return out


def sample(P, s):
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    q = lambda v: np.array([np.interp(v, L, P[:, 0]), np.interp(v, L, P[:, 1])])  # noqa: E731
    t = q(min(s + 2, L[-1])) - q(max(s - 2, 0)); return q(s), t / np.hypot(*t)


def on_path(o, T):
    P = np.array(o["P"]); L = np.hypot(*np.diff(P, axis=0).T).sum(); D = []
    g = 130.0; f = g + 402.3 if o["kind"] == "drag" else L - 25.0
    if o["kind"] == "drag": g = 140.0; f = g + 402.3          # past the bend off the main road
    def mid(s):                                              # the road's middle beside the stored line (v103 moved some lines by a metre or two)
        p, t = sample(P, s); n = np.array([-t[1], t[0]]); v = np.arange(-9, 9.01, 0.25); k = np.array([not np.isnan(height(T, p + n * q)) for q in v])
        if not k.any(): return 0.0
        i = int(np.argmin(np.where(k, np.abs(v), 99))); a = b = i
        while a > 0 and k[a - 1]: a -= 1
        while b < len(v) - 1 and k[b + 1]: b += 1
        return 0.0 if v[a] <= -2.4 and v[b] >= 2.4 else float((v[a] + v[b]) / 2)
    def at(nm, s, lat):
        p, t = sample(P, s); lat += mid(s); p = p + np.array([-t[1], t[0]]) * lat; z = height(T, p)
        if np.isnan(z) and "START" not in nm.replace("AB_START", "") and "PIT" not in nm:
            z = height(T, sample(P, s)[0])                   # a gate post may stand beside the road
        if np.isnan(z): bad.append(nm)
        D.append(empty(nm, p, z, t))
    bad = []
    for nm, s in (("AC_AB_START", g), ("AC_AB_FINISH", f), ("AC_TIME_0", (g + f) / 2)): at(nm + "_L", s, 4.0); at(nm + "_R", s, -4.0)
    at("AC_HOTLAP_START_0", g - 10, 0.0)
    for k in range(N):
        if o["kind"] == "drag": s, lat = g - 4 - 8 * (k // 2), 1.6 if k % 2 == 0 else -1.6      # side by side
        else: s, lat = g - 8 - 8 * k, 1.4 if k % 2 == 0 else -1.4
        at("AC_START_%d" % k, s, lat)
        at("AC_PIT_%d" % k, g - 12 - 8 * k if o["kind"] != "drag" else g - 56 - 6 * k, -lat if o["kind"] != "drag" else lat)
    p, t = sample(P, g); return D, bad, p + np.array([-t[1], t[0]]) * mid(g)


def on_lot(o, T, O, gates):
    from matplotlib.path import Path
    P = np.array(o["P"]); e = np.diff(P, axis=0); k = int(np.argmax(np.hypot(*e.T))); u = e[k] / np.hypot(*e[k]); v = np.array([-u[1], u[0]]); c = P.mean(0)
    pts = []
    for t in O:                                              # what stands on it, as points
        m = max(1, int(np.ceil(np.ptp(t[:, :2], axis=0).max() / 0.5))); m = min(m, 20)
        i, j = np.meshgrid(np.arange(m + 1), np.arange(m + 1)); q = i + j <= m; a, b = i[q] / m, j[q] / m
        pts.append(t[0] * (1 - a - b)[:, None] + t[1] * a[:, None] + t[2] * b[:, None])
    Q = np.vstack(pts) if pts else np.zeros((0, 3)); z0 = height(T, c)
    if np.isnan(z0): z0 = np.median(T[:, :, 2])
    if o.get("clear"): Q = Q[:0]                             # its parked cars are left out by the build (landmarks.py)
    Q = Q[(Q[:, 2] > z0 - 3) & (Q[:, 2] < z0 + 4)]; path = Path(P); ext = np.abs((P - c) @ u).max(), np.abs((P - c) @ v).max()
    free = []
    for a in np.arange(-ext[0], ext[0], 2.0):
        for b in np.arange(-ext[1], ext[1], 1.0):
            p = c + u * a + v * b
            cor = [p + u * x + v * y for x in (-2.8, 0, 2.8) for y in (-1.3, 1.3)]
            if not path.contains_points(cor).all(): continue
            zz = [height(T, w) for w in cor]
            if np.isnan(zz).any() or np.ptp(zz) > 0.7: continue
            d = (Q[:, :2] - p); z = np.mean(zz)
            if ((np.abs(d @ u) < 3.1) & (np.abs(d @ v) < 1.5) & (Q[:, 2] > z + 0.12) & (Q[:, 2] < z + 2.5)).any(): continue
            free.append((p, z))
    free.sort(key=lambda f: np.hypot(*(f[0] - c))); sel = []
    for p, z in free:
        if all(abs((p - q) @ u) > 6.4 or abs((p - q) @ v) > 3.2 for q, _ in sel): sel.append((p, z))
        if len(sel) == 2 * N: break
    if len(sel) < N: return None, ["only %d free places" % len(sel)], c
    D = [empty("AC_START_%d" % k, *sel[k], u) for k in range(N)] + [empty("AC_PIT_%d" % k, *sel[(N + k) % len(sel)], u) for k in range(N)]
    return D + [empty("AC_HOTLAP_START_0", *sel[0], u)] + [g for g in gates if g[0].startswith("AC_TIME")], [], sel[0][0]


def on(D):
    import ac_package as AP
    from PIL import Image, ImageDraw
    off(D)
    S = json.load(open(H + "/cache_shared/spots.json", encoding="utf-8")); L = json.load(open(D + "/layouts.json", encoding="utf-8"))
    B = []
    for o in S:
        P = np.array(o["P"])
        if o["kind"] == "lot": B.append((P.min(0) - 5, P.max(0) + 5)); continue
        Q = P[np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))] < 400]; B.append((P.min(0) - 12, P.max(0) + 12))
    R, O = ground(D, B); ST = {}
    for k in L:                                              # the village starts and where they are
        d = {n: m for n, m in dummies(D + "/layout_%s.kn5" % k)}
        if "AC_START_0" in d and "traffic" not in k and "touge" not in k: ST[k] = (d["AC_START_0"][3][0], -d["AC_START_0"][3][2])
    made = []
    for o, T, ob in zip(S, R, O):
        if len(T) == 0: print("LEFT OUT %s: no road of the map there" % o["slug"]); continue
        c = np.array(o["P"][0]); near = min(ST, key=lambda k: np.hypot(ST[k][0] - c[0], ST[k][1] - c[1])); gates = dummies(D + "/layout_%s.kn5" % near)
        E, bad, p0 = on_lot(o, T, ob, gates) if o["kind"] == "lot" else on_path(o, T)
        if bad: print("LEFT OUT %s: %s" % (o["slug"], bad)); continue
        k = o["slug"]; z = height(T, p0)
        AP.write_layout_kn5(D + "/layout_%s.kn5" % k, E, (p0[0], p0[1], z), H + "/textures", H + "/cache_shared/dds_spots")
        for r, _, fs in os.walk(D + "/" + near):
            for f in fs: _link(os.path.join(r, f), os.path.join(D, k, os.path.relpath(os.path.join(r, f), D + "/" + near)))
        with open(D + "/models_%s.ini" % near, encoding="utf-8", newline="") as h: t = h.read()
        with open(D + "/models_%s.ini" % k, "w", encoding="utf-8", newline="") as h: h.write(t.replace("layout_%s.kn5" % near, "layout_%s.kn5" % k))
        ud = D + "/ui/" + k; os.makedirs(ud); ui = json.load(open(D + "/ui/%s/ui_track.json" % near, encoding="utf-8"))
        ui.update(name=ui["name"].split(" - start ")[0] + " - " + o["name"], city=o["name"].split(": ")[1], run="free roam" if o["kind"] == "lot" else "point-to-point",
                  description=o["name"] + (". Free roam over the whole map from here." if o["kind"] == "lot" else ". Timed from the start gate to the finish gate (A to B)."))
        json.dump(ui, open(ud + "/ui_track.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        _link(D + "/ui/%s/preview.png" % near, ud + "/preview.png")
        ini = dict(l.strip().split("=", 1) for l in open(D + "/%s/data/map.ini" % near, encoding="utf-8") if "=" in l)
        m = Image.open(D + "/%s/map.png" % near).convert("RGBA"); q = 500.0 / max(m.size); s = float(ini["SCALE_FACTOR"])
        a = m.resize((int(m.width * q), int(m.height * q)), Image.LANCZOS).split()[3].point(lambda v: min(255, int(v * 2.2)))
        im = Image.new("RGBA", (a.width + 24, a.height + 24)); im.paste(Image.merge("RGBA", (a.point(lambda v: 255),) * 3 + (a,)), (12, 12))
        x, y = (p0[0] + float(ini["X_OFFSET"])) / s * q + 12, (-p0[1] + float(ini["Z_OFFSET"])) / s * q + 12
        ImageDraw.Draw(im).ellipse((x - 8, y - 8, x + 8, y + 8), fill=(255, 64, 40, 255), outline=(255, 255, 255, 255), width=2); im.save(ud + "/outline.png")
        made.append(k); P = np.array(o["P"]); dist = np.hypot(*np.diff(P, axis=0).T).sum()
        print("%s: start (%.0f, %.0f) at %.1f m, like %s%s" % (k, *p0, z, near, "" if o["kind"] == "lot" else ", %.1f km" % (dist / 1000)))
    _json(D + "/layouts.json", L + made); check(D)


def check(D):
    S = {o["slug"]: o for o in json.load(open(H + "/cache_shared/spots.json", encoding="utf-8"))}
    for k in json.load(open(D + "/layouts.json", encoding="utf-8")):
        if k not in S: continue
        d = dummies(D + "/layout_%s.kn5" % k); n = [a for a, _ in d]; M = np.array([m for _, m in d]); s = np.array([m[3][:3] for a, m in d if a.startswith(("AC_START", "AC_PIT"))])
        g = np.sqrt(((s[:, None] - s[None]) ** 2).sum(-1)); np.fill_diagonal(g, 9e9)
        ok = len(n) == len(set(n)) and np.isfinite(M).all() and sum(a.startswith("AC_START") for a in n) == N and sum(a.startswith("AC_PIT") for a in n) == N and os.path.exists(D + "/%s/ai/fast_lane.ai" % k)
        print("check %s: %s, %d objects, nearest two places %.1f m apart" % (k, "OK" if ok else "BAD", len(n), g.min()))


if __name__ == "__main__":
    {"on": on, "off": off, "check": check}[sys.argv[1]](sys.argv[2].rstrip("/\\"))
