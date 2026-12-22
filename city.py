"""
city.py - the town layer of the open world (Ajka): what makes a town street read as a town street.

  zebras()          painted zebra crossings + blue crossing signs at OSM crossings on the streets
  junction_lines()  give-way (dashed) / stop (solid) lines and signs where a minor street meets a main road, the loop
                    road or a roundabout
  signals()         signalled junctions (OSM highway=traffic_signals): stop line, zebra and a signal post on every
                    approach, a mast arm over the lane on the main roads
  rings()           roundabout islands (kerb, domed lawn, trees), entry give-way lines with yield + roundabout signs
  shopfronts()      ground-floor glass fronts and name boards on the buildings that hold OSM shops / cafes / banks
                    (one texture atlas for all names, brand colours where known)
  street_parking()  cars parked along the town streets, more of them by the housing-estate blocks
  avenue_trees()    trees between kerb and footpath along the main town roads
  parks()           trees in OSM parks
  fuel brands       MOL / Shell / OMV / MPetrol colours for the fuel station canopy bands and price pylons
                    (landmarks.fuel_station uses fuel_key / fuel_mat)
(c) OpenStreetMap contributors, ODbL.
"""
import math
import os

import numpy as np

MATERIALS = ["det_shopatlas", "det_sig_red", "det_sig_green", "det_sig_red_off", "det_sig_amber_off", "det_sig_green_off", "det_fuel_mol", "det_fuel_shell", "det_fuel_omv", "det_fuel_mpetrol",
             "det_fuel_generic"]
SIGN_KEYS = ["yield", "stop", "r_roundabout"]          # Mapillary-style painted sign faces used here (det_sg_*)

ATLAS_COLS, ATLAS_ROWS = 2, 64
SLOTS = []                                              # (text, bg, fg) per atlas slot, filled while building
BRANDS = {   # brand / chain -> (bg, fg)
    "coop": ((210, 30, 40), (255, 255, 255)), "spar": ((0, 120, 60), (255, 255, 255)),
    "dm": ((255, 255, 255), (0, 60, 140)), "rossmann": ((200, 20, 40), (255, 255, 255)),
    "kik": ((255, 255, 255), (220, 20, 40)), "pepco": ((0, 0, 0), (255, 255, 255)),
    "fressnapf": ((0, 110, 60), (255, 230, 0)), "euronics": ((0, 50, 120), (255, 200, 0)),
    "telekom": ((226, 0, 116), (255, 255, 255)), "yettel": ((180, 255, 0), (20, 20, 20)),
    "one": ((255, 255, 255), (0, 160, 80)), "nemzeti dohánybolt": ((70, 40, 30), (240, 200, 120)),
    "otp": ((0, 110, 60), (255, 255, 255)), "otp bank": ((0, 110, 60), (255, 255, 255)),
    "k&h": ((0, 70, 150), (255, 255, 255)), "erste": ((0, 80, 160), (255, 255, 255)),
    "mbh": ((0, 50, 100), (255, 255, 255)), "posta": ((215, 25, 30), (255, 255, 255)),
    "lipóti pékség": ((140, 20, 30), (255, 230, 180)), "ofotért": ((0, 90, 160), (255, 255, 255)),
    "extra shop": ((230, 120, 0), (255, 255, 255)), "amplifon": ((200, 30, 40), (255, 255, 255)),
    "scitec nutrition": ((20, 20, 20), (240, 30, 40)), "penny": ((205, 22, 32), (255, 255, 255)),
    "lidl": ((0, 80, 170), (255, 220, 0)), "aldi": ((0, 50, 120), (255, 255, 255)),
    "tesco": ((18, 62, 150), (250, 250, 250)), "cba": ((210, 20, 30), (255, 255, 255)),
    "patika": ((0, 130, 70), (255, 255, 255)), "gyógyszertár": ((0, 130, 70), (255, 255, 255)),
}
TYPE_LABEL = {
    "tobacco": "Nemzeti Dohánybolt", "bakery": "Pékség", "pharmacy": "Gyógyszertár", "hairdresser": "Fodrászat",
    "beauty": "Szépségszalon", "butcher": "Hentes", "florist": "Virágbolt", "clothes": "Ruházat",
    "convenience": "ABC", "supermarket": "ABC", "optician": "Optika", "mobile_phone": "Mobil", "books": "Könyv",
    "toys": "Játék", "jewelry": "Ékszer", "pastry": "Cukrászda", "confectionery": "Cukrászda", "cafe": "Kávézó",
    "restaurant": "Étterem", "pub": "Söröző", "bar": "Bár", "fast_food": "Büfé", "bank": "Bank", "lottery": "Lottózó",
    "car_repair": "Autószerviz", "car_parts": "Autósbolt", "tyres": "Gumiszerviz", "stationery": "Papír-írószer",
    "pet": "Állateledel", "electronics": "Műszaki", "chemist": "Drogéria", "shoes": "Cipő", "wine": "Borszaküzlet",
}
PALETTE = [((28, 60, 110), (255, 255, 255)), ((150, 30, 40), (255, 240, 220)), ((30, 100, 60), (255, 255, 255)),
           ((240, 240, 236), (40, 40, 40)), ((60, 60, 64), (255, 210, 60)), ((200, 120, 20), (255, 255, 255)),
           ((90, 40, 100), (255, 255, 255)), ((0, 120, 140), (255, 255, 255))]
FUEL = {"mol": ("MOL", (245, 245, 245), (225, 30, 40), (0, 140, 80)),
        "shell": ("Shell", (250, 205, 0), (220, 30, 30), (220, 30, 30)),
        "omv": ("OMV", (245, 245, 245), (0, 60, 140), (120, 190, 40)),
        "mpetrol": ("MPetrol", (240, 120, 0), (255, 255, 255), (60, 60, 60)),
        "generic": ("BENZINKÚT", (40, 90, 160), (255, 255, 255), (255, 255, 255))}


def fuel_key(tags):
    s = ((tags or {}).get("brand") or (tags or {}).get("name") or "").lower().replace(" ", "")
    for k in ("mol", "shell", "omv", "mpetrol"):
        if k in s:
            return k
    return "generic"


# ------------------------------------------------------------------ textures
def make_textures(tex_dir):
    from PIL import Image, ImageDraw
    import detail_textures as DT
    import photo_tex
    if not os.path.exists(os.path.join(tex_dir, "det_streetm_diff.png")):
        photo_tex.make_road(tex_dir, 7.0, 12.0, seed=21, markings=True, centre_line=True, edge_lines=True,
                            name="det_streetm", worn=0.1)
    if not os.path.exists(os.path.join(tex_dir, "det_streetr_diff.png")):
        photo_tex.make_road(tex_dir, 7.0, 12.0, seed=23, markings=True, centre_line=False, edge_lines=True,
                            name="det_streetr", worn=0.05)
    # names atlas: 2 columns x 64 rows of 1024 x 128 boards
    W, H = 1024, 128
    im = Image.new("RGB", (W * ATLAS_COLS, H * ATLAS_ROWS), (60, 60, 60))
    for s, (text, bg, fg) in enumerate(SLOTS[:ATLAS_COLS * ATLAS_ROWS]):
        c, r = s % ATLAS_COLS, s // ATLAS_COLS
        tile = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(tile)
        d.rectangle((0, 0, W - 1, H - 1), outline=tuple(int(v * 0.7) for v in bg), width=6)
        f = DT._fit_font(text, W - 70, int(H * 0.66))
        b = d.textbbox((0, 0), text, font=f)
        d.text(((W - (b[2] - b[0])) / 2 - b[0], (H - (b[3] - b[1])) / 2 - b[1]), text, font=f, fill=fg)
        im.paste(tile, (c * W, r * H))
    im.save(os.path.join(tex_dir, "det_shopatlas_diff.png"))
    # v101 (the signals looked red and green at once, and the amber lens was the street lamps' own glass: it shone as a street
    # lamp at night): lit lamps have their own two materials (ext_config lights them), the others are dark lenses
    for k, c in (("red", (235, 28, 22)), ("green", (30, 225, 120)), ("red_off", (52, 14, 13)), ("amber_off", (54, 38, 10)),
                 ("green_off", (10, 40, 27))):
        Image.new("RGB", (64, 64), c).save(os.path.join(tex_dir, "det_sig_%s_diff.png" % k))
    for k, (text, bg, fg, stripe) in FUEL.items():
        DT._text_band(os.path.join(tex_dir, "det_fuel_%s_diff.png" % k), text, bg, fg, underline=[stripe, stripe])


def _slot(text, key=None, salt=0):
    k = (key or text).lower().strip()
    bg, fg = BRANDS.get(k) or BRANDS.get(k.split()[0] if k else "", None) or PALETTE[(hash(k) + salt) % len(PALETTE)]
    for s, (t, b, f) in enumerate(SLOTS):
        if t == text and b == bg:
            return s
    if len(SLOTS) >= ATLAS_COLS * ATLAS_ROWS:
        return None
    SLOTS.append((text, bg, fg))
    return len(SLOTS) - 1


def _slot_uv(s):
    c, r = s % ATLAS_COLS, s // ATLAS_COLS
    u0, u1 = c / ATLAS_COLS, (c + 1) / ATLAS_COLS
    v1, v0 = 1.0 - r / ATLAS_ROWS, 1.0 - (r + 1) / ATLAS_ROWS
    return ((u0, v0), (u1, v0), (u1, v1), (u0, v1))


# ------------------------------------------------------------------ street helpers
class _St:
    """street sample access for B.S (global sample index k)"""

    def __init__(self, B):
        self.B, self.S = B, B.S
        self.zb = float(B.c.get("base", 0.0))
        self.off = np.cumsum([0] + [len(w["P"]) for w in self.S["ways"]])

    def way(self, k):
        return self.S["ways"][int(self.S["swid"][k])]

    def frame(self, k):
        S = self.S
        wid = S["swid"][k]
        k0 = k - 1 if k > 0 and S["swid"][k - 1] == wid else k
        k1 = k + 1 if k + 1 < len(S["sx"]) and S["swid"][k + 1] == wid else k
        t = np.array([S["sx"][k1] - S["sx"][k0], S["sy"][k1] - S["sy"][k0]])
        t /= max(np.linalg.norm(t), 1e-9)
        return t, np.array([-t[1], t[0]])

    def surf(self, k):
        return float(self.S["sz"][k]) - self.zb + 0.05 + 0.004 * self.way(k)["prio"]

    def zf(self, k):
        """paint height function for street sample k: 12 mm over the street mesh at each corner (the mesh bends
        where it blends into a junction, a flat bar at the sample height sank in or floated)"""
        import streets as ST
        prio = self.way(k)["prio"]
        n, c = int(self.S["swid"][k]), self.xy(k)
        return lambda pts: ST.ribbon_z(self.B, self.S, np.asarray(pts, float), prio, own=n,
                                       C=np.tile(c, (len(pts), 1))) + 0.012

    def zfn(self, n, c):
        """the same for way n round its centre point c"""
        import streets as ST
        prio = self.S["ways"][n]["prio"]
        return lambda pts: ST.ribbon_z(self.B, self.S, np.asarray(pts, float), prio, own=n, C=np.tile(c, (len(pts), 1))) + 0.012

    def xy(self, k):
        return np.array([self.S["sx"][k], self.S["sy"][k]])


def _flat_quad(B, mat, pts, z, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
    p = [(float(q[0]), float(q[1]), float(zz)) for q, zz in zip(pts, z if np.ndim(z) else [z] * 4)]
    cz = (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[2][0] - p[0][0]) * (p[1][1] - p[0][1])
    if cz < 0:
        p = p[::-1]
        uv = uv[::-1]
    B.g.quad(mat, *p, uv=uv)


def _bar(B, c, t, a0, a1, b0, b1, z):
    """painted rectangle: a = along t, b = across (left normal); on a surface that bends (z a function) in pieces, or
    the middle of a 4 m bar sinks into the road"""
    n = np.array([-t[1], t[0]])
    m = max(1, int(math.ceil(abs(a1 - a0) / 0.7))) if callable(z) else 1
    k = max(1, int(math.ceil(abs(b1 - b0) / 0.8))) if callable(z) else 1
    A, C = np.linspace(a0, a1, m + 1), np.linspace(b0, b1, k + 1)
    pts = np.array([c + t * a + n * b for a in A for b in C])
    zz = z(pts) if callable(z) else np.full(len(pts), float(z))
    for i in range(m):
        for j in range(k):
            q = [i * (k + 1) + j, (i + 1) * (k + 1) + j, (i + 1) * (k + 1) + j + 1, i * (k + 1) + j + 1]
            _flat_quad(B, "det_paint", [pts[v] for v in q], [zz[v] for v in q])


def _off_net(B, p):
    """a sign's foot never on the streets' asphalt: moved out along the distance field, or None where there is no room"""
    S = getattr(B, "S", None)
    if not S or S.get("net") is None:
        return p
    import roadnet as NET
    q = np.array([float(p[0]), float(p[1])])
    f = float(NET.field_at(S, q[None])[0])
    if f >= 0.15:
        return p
    for _ in range(10):
        e = 0.4
        F = NET.field_at(S, q + e * np.array([[1.0, 0], [-1, 0], [0, 1], [0, -1]]))
        g = np.array([F[0] - F[1], F[2] - F[3]])
        n = float(np.hypot(*g))
        if n < 1e-6:
            break
        q = q + g / n * float(np.clip(0.5 - f, 0.2, 1.5))
        f = float(NET.field_at(S, q[None])[0])
        if f >= 0.4:
            break
    if f < 0.15 or np.hypot(q[0] - p[0], q[1] - p[1]) > 5.0:
        B.notes["signs_without_room"] = B.notes.get("signs_without_room", 0) + 1
        return None
    B.notes["signs_moved_off_asphalt"] = B.notes.get("signs_moved_off_asphalt", 0) + 1
    return np.array([q[0], q[1]] + [float(v) for v in list(p)[2:]])


def sign(B, p, face, faces, h_top=2.4, size=0.65, post=True, src="rule", **info):
    """v102: with a sign plan (signplan.py) signs are asked for first and put up together at the end"""
    import signplan as SP_
    if SP_.on() and not any(f in ("det_busstop",) for f in faces) and src != "now":
        SP_.ask(B, p, face, faces, h_top, size, post, src, info)
        return
    _sign_draw(B, p, face, faces, h_top, size, post)


def _sign_draw(B, p, face, faces, h_top=2.4, size=0.65, post=True):
    """post at p with sign boards stacked from h_top down; face = unit 2-D vector the boards look along (towards
    the driver who should read them); faces = [material, ...]"""
    if hasattr(B, "off_asphalt"):
        p = np.array(B.off_asphalt(float(p[0]), float(p[1]), 0.7))
    p = _off_net(B, p)
    if p is None:
        return
    if hasattr(B, "out_of_buildings"):                     # v101: no sign inside a house (the driver: things overlap)
        q_ = B.out_of_buildings(float(p[0]), float(p[1]))
        if q_ is None:
            B.notes["signs_in_building_dropped"] = B.notes.get("signs_in_building_dropped", 0) + 1
            return
        p = np.array(q_, float)
    f = np.asarray(face, float)
    f = f / max(np.linalg.norm(f), 1e-9)
    # v101: two signs a hand apart (two Mapillary detections of one post, a yield sign by a crossing sign) share one
    # post: the second's boards go under the first's, or on its back when they face the other way
    reg = B.__dict__.setdefault("_sign_posts", {})
    key = (int(math.floor(p[0] / 2.0)), int(math.floor(p[1] / 2.0)))
    old_ = None
    if post:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for e in reg.get((key[0] + dx, key[1] + dy), ()):
                    if np.hypot(e["p"][0] - p[0], e["p"][1] - p[1]) < 1.0 and (old_ is None or
                            np.hypot(e["p"][0] - p[0], e["p"][1] - p[1]) < np.hypot(old_["p"][0] - p[0], old_["p"][1] - p[1])):
                        old_ = e
    if old_ is not None:
        p, zg = old_["p"], old_["zg"]
        n_b = len(faces)
        if float(np.dot(f, old_["f"])) <= -0.5 and old_["back"] is None:
            h_top = old_["top"]                            # back to back, at the same height
            old_["back"] = h_top - n_b * (size + 0.08)
        else:
            low = min(old_["low"], old_["back"] if old_["back"] is not None else 1e9)
            h_top = low - 0.06
            if h_top - n_b * (size + 0.08) < 0.9:          # no room under it: on top, the post a little longer
                h_top = old_["top"] + n_b * (size + 0.08)
                B.g.box("det_metal", (p[0], p[1], zg + old_["top"] - 0.05), (0.07, 0.07, h_top - old_["top"] + 0.05), uv_full=True)
                old_["top"] = h_top
            else:
                old_["low"] = h_top - n_b * (size + 0.08)
        B.notes["signs_on_a_shared_post"] = B.notes.get("signs_on_a_shared_post", 0) + 1
    else:
        zg = B.ground(float(p[0]), float(p[1]))
        if post:
            B.g.box("det_metal", (p[0], p[1], zg - 0.3), (0.07, 0.07, h_top + 0.3), uv_full=True)
            reg.setdefault(key, []).append(dict(p=np.asarray(p, float).copy(), zg=zg, f=f, top=h_top,
                                                low=h_top - len(faces) * (size + 0.08), back=None))
    r = np.array([-f[1], f[0]])
    c = np.asarray(p, float) + f * 0.05
    z = zg + h_top
    for mat in faces:
        a, b = c - r * size / 2, c + r * size / 2
        B.g.quad(mat, (a[0], a[1], z - size), (b[0], b[1], z - size), (b[0], b[1], z), (a[0], a[1], z))
        a2, b2 = a - f * 0.02, b - f * 0.02
        B.g.quad("det_signback", (b2[0], b2[1], z - size), (a2[0], a2[1], z - size), (a2[0], a2[1], z), (b2[0], b2[1], z))
        z -= size + 0.08


# ------------------------------------------------------------------ crossings, junction lines
def zebras(B, X, nodes):
    """zebra crossings and their signs: junctions.crossings on the one-piece network (its signal zebras are drawn by
    signals()), else at the mapped nodes"""
    S = B.S
    n = 0
    if S.get("net") is not None:
        import junctions as JN
        for zb in JN.crossings(S, B.nearest, B.hw):
            if zb["src"] == "signal":
                continue
            c, t, half = zb["c"], zb["t"], zb["half"]
            nrm = np.array([-t[1], t[0]])
            z = X.zfn(zb["n"], c)
            u = -half + 0.45
            while u + 0.5 <= half - 0.35:
                _bar(B, c, t, -2.0, 2.0, u, u + 0.5, z)
                u += 1.0
            if S["ways"][zb["n"]]["prio"] >= 3:
                sign(B, c - nrm * (half + 0.8) - t * 2.6, -t, ["det_sign_crossing"], zebra=zb["src"], way=S["ways"][zb["n"]])
                if not S["ways"][zb["n"]].get("oneway"):
                    sign(B, c + nrm * (half + 0.8) + t * 2.6, t, ["det_sign_crossing"], zebra=zb["src"], way=S["ways"][zb["n"]])
            n += 1
        B.notes["street_zebras"] = n
        return
    sidx = B.sidx
    for px, py in nodes:
        k, d = sidx.query(px, py)
        if k is None or d > S["shw"][k] + 0.5 or X.way(k).get("ring"):
            continue
        if B.nearest(px, py)[1] < B.hw + 4.0:
            continue                                         # on the loop road: landmarks.crossings draws it
        t, nrm = X.frame(k)
        half = float(S["shw"][k])
        c = X.xy(k)
        z = X.zf(k)
        u = -half + 0.45
        while u + 0.5 <= half - 0.35:
            _bar(B, c, t, -2.0, 2.0, u, u + 0.5, z)
            u += 1.0
        sign(B, c - nrm * (half + 0.8) - t * 1.2, -t, ["det_sign_crossing"])
        sign(B, c + nrm * (half + 0.8) + t * 1.2, t, ["det_sign_crossing"])
        n += 1
    B.notes["street_zebras"] = n


def _dominant(B, X, k, prio):
    """is street sample k inside a higher-priority carriageway (another street, a ring, the loop)? -> (kind, idx)"""
    S = B.S
    i, d = B.nearest(float(S["sx"][k]), float(S["sy"][k]))
    if d < B.hw_at(i) + 0.6:
        return "loop", i
    sidx = B.sidx
    px, py = S["sx"][k], S["sy"][k]
    cx, cy = int(px // sidx.cell), int(py // sidx.cell)
    best = None
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for kk in sidx.g.get((cx + dx, cy + dy), ()):
                if S["swid"][kk] == S["swid"][k] or S["sprio"][kk] <= prio:
                    continue
                dd = math.hypot(S["sx"][kk] - px, S["sy"][kk] - py)
                if dd < S["shw"][kk] + 0.6 and (best is None or dd < best[1]):
                    best = (kk, dd)
    return ("street", best[0]) if best else (None, None)


MINOR = ("residential", "living_street", "service", "unclassified", "track")


def _same_rank(B, X, n, end, main, stop_xy):
    """a main road ending on another of its own class: give-way line and sign where its own kerbs are still straight"""
    import roadnet as NET
    import streets as ST
    S = B.S
    w = S["ways"][n]
    if w.get("oneway") and end == 0:
        return
    P = w["P"] if end == 0 else w["P"][::-1]               # from the junction outwards
    half = w["w"] / 2
    m = None
    cov = ST.other_cover(S, P[:12], n, 0.6, min_prio=w["prio"])
    for q in range(1, min(12, len(P) - 1)):
        if not cov[q:min(q + 2, len(P))].any():
            m = q
            break
    if m is None:
        return
    pm = P[m]
    t_in = P[m - 1] - P[m + 1]
    t_in = t_in / max(np.linalg.norm(t_in), 1e-9)
    right = np.array([t_in[1], -t_in[0]])
    z = X.zfn(n, pm)
    u = (0.0 if not w.get("oneway") else -half + 0.2) + 0.1
    while u + 0.5 <= half - 0.15:
        _bar(B, pm, t_in, -0.15, 0.15, -(u + 0.5), -u, z)
        u += 1.0
    q = pm + right * (half + 1.6) - t_in * 0.5
    if w["prio"] >= 5 and B.road_dist(float(q[0]), float(q[1])) > B.hw + 0.3 and NET.field_at(S, q[None])[0] > 0.4:
        sign(B, q, -t_in, ["det_sg_yield"], way=w, main=S["ways"][main])               # (little streets: the line alone)


def junction_lines(B, X, stop_nodes):
    """where a minor street meets a main road / the loop / a roundabout: transverse line across the incoming lane
    (dashed = give way, solid = stop) and the matching sign on the right"""
    S = B.S
    n_gw = n_stop = 0
    side, sig_nd = {}, []
    if S.get("net") is not None:
        import junctions as JN
        side = JN.lines(S)[1]
        sig_nd = list({a_["node"] for a_ in JN.signal_approaches(S)})
    stop_xy = np.array(stop_nodes) if len(stop_nodes) else np.zeros((0, 2))
    for n, w in enumerate(S["ways"]):
        if w.get("ring") or len(w["P"]) < 4 or w.get("aux"):
            continue
        g0 = int(X.off[n])
        for end in (0, len(w["P"]) - 1):
            if (n, 0 if end == 0 else 1) in S.get("rb_cut_s", {}):
                continue                                   # a roundabout arm: roundabouts.py marks its entry
            if sig_nd and min(math.hypot(w["P"][end][0] - a_, w["P"][end][1] - b_) for a_, b_ in sig_nd) < 12.0:
                continue                                   # at the lights: stop lines
            main = side.get((n, 0 if end == 0 else 1)) if w["prio"] >= 3 and w["w"] >= 4.4 else None
            if main is not None and (w.get("dual") or S["ways"][main].get("dual") or (
                    w.get("oneway") and w.get("name") and w.get("name") == S["ways"][main].get("name"))):
                # v101: one carriageway of a divided road where it parts from (or joins) its own road is no side road:
                # no give-way line across it (road 8's 2x2 start east of Ajka and at Herend)
                B.notes["carriageway_split_no_line"] = B.notes.get("carriageway_split_no_line", 0) + 1
                continue
            if main is not None:
                _same_rank(B, X, n, end, main, stop_xy)
                n_gw += 1
                continue
            kind, other = _dominant(B, X, g0 + end, w["prio"])
            if kind is None or (w["cls"] not in MINOR and (kind == "loop" or w["prio"] >= X.way(other)["prio"] or w["cls"] == "cycleway"
                                                                          or not (w.get("term") or (True, True))[0 if end == 0 else 1])):
                continue
            if kind == "street" and X.way(other)["prio"] < 5 and not X.way(other).get("ring") and (w["prio"] < 3 or w["w"] < 4.4):
                continue                                   # yards and alleys: no markings
            step = 1 if end == 0 else -1
            m = end
            for _ in range(12):
                m += step
                if not 0 <= m < len(w["P"]):
                    break
                if _dominant(B, X, g0 + m, w["prio"])[0] is None:
                    break
            if not 0 <= m < len(w["P"]) or abs(m - end) >= 12:
                continue
            if w.get("oneway") and end == 0:
                continue                                   # a one-way street leaving the junction
            pm = w["P"][m]
            t_in = w["P"][end] - pm
            t_in /= max(np.linalg.norm(t_in), 1e-9)
            if w.get("oneway") and any(v_.get("dual") and np.hypot(*(np.asarray(v_["P"]) - w["P"][end]).T).min() < 9.0 for v_ in S["ways"]):
                continue                                   # a slip road merging into a dual carriageway
            right = np.array([t_in[1], -t_in[0]])
            half = w["w"] / 2
            z = X.zf(g0 + m)
            is_stop = len(stop_xy) and np.hypot(stop_xy[:, 0] - pm[0], stop_xy[:, 1] - pm[1]).min() < 20.0
            lane0 = 0.0 if not w.get("oneway") else -half + 0.2
            if is_stop:
                _bar(B, pm, t_in, -0.25, 0.25, -(half - 0.2), -lane0, z)
            else:
                u = lane0 + 0.1
                while u + 0.5 <= half - 0.15:
                    _bar(B, pm, t_in, -0.15, 0.15, -(u + 0.5), -u, z)
                    u += 1.0
            q = pm + right * (half + 0.8) - t_in * 0.5
            if B.road_dist(float(q[0]), float(q[1])) > B.hw + 0.3:
                sign(B, q, -t_in, ["det_sg_stop" if is_stop else "det_sg_yield"], way=w, main="loop" if kind == "loop" else X.way(other))
            n_stop += bool(is_stop)
            n_gw += not is_stop
    B.notes["give_way_lines"] = n_gw
    B.notes["stop_lines"] = n_stop


# ------------------------------------------------------------------ signalled junctions
def _disc(B, mat, c, n, r, sides=10):
    """a flat round face at c looking along n (2-D unit vector), vertical"""
    s1 = np.array([-n[1], n[0], 0.0])
    s2 = np.array([0.0, 0.0, 1.0])
    ang = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    V = [tuple(c)] + [tuple(np.asarray(c) + r * (math.cos(a) * s1 + math.sin(a) * s2)) for a in ang]
    F = [[0, 1 + k, 1 + (k + 1) % sides] for k in range(sides)]        # (s1 x s2 = n: counter-clockwise seen from n)
    B.g.add(mat, np.array(V, float), F, np.zeros((len(V), 2)))


def _signal_head(B, p, z, face, lamps=("red", "amber", "green"), plate=True, lit="red"):
    """a signal head with its bottom at z: dark housing, a black back plate (the big roads), round lamps with visors; only
    the lamp `lit` shines"""
    lamps = ["det_sig_" + k + ("" if k == lit else "_off") for k in lamps]
    f = np.asarray(face, float)
    f = f / max(float(np.hypot(*f)), 1e-9)
    yaw = math.atan2(f[1], f[0]) + math.pi / 2
    n = len(lamps)
    hh = 0.32 * n + 0.06
    B.g.box("det_signback", (p[0], p[1], z), (0.3, 0.24, hh), yaw=yaw, uv_full=True)
    if plate:
        q = np.asarray(p) - f * 0.13
        B.g.box("det_signback", (q[0], q[1], z - 0.1), (0.56, 0.03, hh + 0.2), yaw=yaw, uv_full=True)
    for k, mat in enumerate(lamps):
        zc = z + hh - 0.19 - 0.32 * k
        q = np.asarray(p) + f * 0.125
        _disc(B, mat, (q[0], q[1], zc), f, 0.1)
        v0, v1 = np.asarray(p) + f * 0.12, np.asarray(p) + f * 0.3
        B.g.tube("det_signback", [(v0[0], v0[1], zc + 0.02), (v1[0], v1[1], zc + 0.06)], 0.12, sides=8)


def _post_at(B, q, clear=0.6):
    """a post's foot: off every road surface (loop, streets) and out of the houses; None where there is no room"""
    if hasattr(B, "off_asphalt"):
        q = np.array(B.off_asphalt(float(q[0]), float(q[1]), clear))
    q = _off_net(B, q)
    if q is not None and hasattr(B, "out_of_buildings"):
        q_ = B.out_of_buildings(float(q[0]), float(q[1]))
        q = None if q_ is None else np.array(q_, float)
    return q


def signals(B, X, nodes):
    """every OSM signalled junction on the streets, per approach: a stop line, a zebra between it and the junction, a
    signal post on the right just behind the stop line (its foot off the asphalt), on the wide and main roads a taller
    post with a back plate and a second post on the left (island / far kerb); at both ends of the zebra a pedestrian signal looking
    across. v101: one post per place (the mast pole was a second box in the first), round lamps with visors and back
    plates, posts kept off every street's asphalt, nothing built twice where two approaches share a corner."""
    S = B.S
    n_app = n_post = n_ped = 0
    import junctions as JN
    if S.get("net") is None:
        S["signal_pts"] = [(float(a), float(b)) for a, b in nodes]
    apps = JN.signal_approaches(S)
    posts = []

    def free(q, r=1.6):
        return all(math.hypot(q[0] - a, q[1] - b) > r for a, b in posts)
    # v101: which way has green: at each junction the road of the highest rank (and the arm across from it), the others red
    go = {}
    for ap in apps:
        k_ = tuple(np.round(ap["node"], 1))
        pr = (S["ways"][ap["n"]]["prio"], S["ways"][ap["n"]]["w"])
        if k_ not in go or pr > go[k_][0]:
            go[k_] = (pr, ap["t_in"])
    for ap in apps:
        n, m, pm, t_in = ap["n"], ap["m"], ap["pm"], ap["t_in"]
        w = S["ways"][n]
        lit = "green" if abs(float(np.dot(go[tuple(np.round(ap["node"], 1))][1], t_in))) > 0.75 else "red"
        right = np.array([t_in[1], -t_in[0]])
        half = w["w"] / 2
        z = X.zf(int(X.off[n]) + m)
        _bar(B, pm, t_in, -0.25, 0.25, -(half - 0.2), 0.0, z)            # stop line, incoming lane
        u = -half + 0.45 if ap.get("zebra", True) else half                 # zebra, whole width (v102: only where the map has one)
        while u + 0.5 <= half - 0.35:
            _bar(B, pm, t_in, 1.0, 5.0, u, u + 0.5, z)
            u += 1.0
        main = w["prio"] >= 5 or half >= 4.5
        post = _post_at(B, pm + right * (half + 0.9) - t_in * 0.3)
        if post is not None and free(post):
            zg = B.ground(float(post[0]), float(post[1]))
            posts.append((float(post[0]), float(post[1])))
            n_post += 1
            # Street View 2026: at Szabadsag ter (secondary roads) grey posts of about 4 m with the heads on top, on
            # the corners and the islands; where road 8 meets Fo ut (primary, 3 lanes) 7 m poles with an arm over the
            # lanes and a head over each lane, one more head on the pole
            arm = w["cls"] in ("trunk", "primary", "trunk_link", "primary_link") or int(w.get("lanes") or 0) >= 3
            if arm:
                B.g.box("det_metal", (post[0], post[1], zg - 0.3), (0.22, 0.22, 7.3), uv_full=True)
                arm_end = pm - right * (half * 0.55) if w.get("oneway") else pm + right * (half * 0.12)   # (over its own lanes)
                v = arm_end - post
                L = float(np.linalg.norm(v))
                if L > 0.5:
                    mid = (post + arm_end) / 2
                    B.g.box("det_metal", (mid[0], mid[1], zg + 6.55), (L, 0.14, 0.14), yaw=math.atan2(v[1], v[0]), uv_full=True)
                    for f in (0.45, 0.9):
                        _signal_head(B, post + v * f, zg + 5.45, -t_in, lit=lit)
            else:
                B.g.box("det_metal", (post[0], post[1], zg - 0.3), (0.14, 0.14, 4.1 if main else 3.75), uv_full=True)
            _signal_head(B, post, zg + (2.75 if main or arm else 2.35), -t_in, plate=main or arm, lit=lit)
        if main:                                                            # the left post: on the island / far kerb
            q = _post_at(B, pm - right * (half + 0.9) - t_in * 0.3) if w.get("oneway") else None
            if q is not None and free(q):
                zg = B.ground(float(q[0]), float(q[1]))
                posts.append((float(q[0]), float(q[1])))
                B.g.box("det_metal", (q[0], q[1], zg - 0.3), (0.13, 0.13, 3.75), uv_full=True)
                _signal_head(B, q, zg + 2.35, -t_in, plate=True, lit=lit)
                n_post += 1
        for sd in (1.0, -1.0) if ap.get("zebra", True) else ():             # pedestrian signals at the zebra ends
            q = _post_at(B, pm + t_in * 3.0 + right * sd * (half + 0.7))
            if q is None or not free(q, 1.2):
                continue
            zg = B.ground(float(q[0]), float(q[1]))
            posts.append((float(q[0]), float(q[1])))
            B.g.box("det_metal", (q[0], q[1], zg - 0.3), (0.1, 0.1, 2.75), uv_full=True)
            _signal_head(B, q, zg + 1.75, -right * sd, lamps=("red", "green"), plate=False,
                         lit="red" if lit == "green" else "green")
            n_ped += 1
        n_app += 1
    B.notes["signal_junctions"] = len({ap["node"] for ap in apps})
    B.notes["signal_approaches"] = n_app
    B.notes["signal_posts"] = n_post
    B.notes["signal_pedestrian_heads"] = n_ped
    B.signal_posts = posts


# ------------------------------------------------------------------ roundabouts
def rings(B, X):
    S = B.S
    done_ = {n_ for rb in S.get("rbs", ()) for n_ in rb["ring_ways"]}     # built whole by roundabouts.py
    ring_ns = [n for n, w in enumerate(S["ways"]) if w.get("ring") and n not in done_]
    clusters = []
    for n in ring_ns:
        P = S["ways"][n]["P"]
        hit = [ci for ci, cl in enumerate(clusters)
               if min(np.hypot(*(S["ways"][m]["P"][[0, -1]][:, None, :] - P[[0, -1]][None, :, :]).T).min()
                      for m in cl) < 3.0]
        if hit:
            merged = sum((clusters[ci] for ci in hit), []) + [n]
            clusters = [cl for ci, cl in enumerate(clusters) if ci not in hit] + [merged]
        else:
            clusters.append([n])
    n_isl = n_entry = 0
    for cl in clusters:
        Q = np.vstack([S["ways"][n]["P"] for n in cl])
        if len(Q) < 6:
            continue
        m = Q.mean(0)
        A = np.c_[Q - m, np.ones(len(Q))]
        sol, *_ = np.linalg.lstsq(A, -((Q - m) ** 2).sum(1), rcond=None)
        cx, cy = -sol[0] / 2, -sol[1] / 2
        R = math.sqrt(max(cx * cx + cy * cy - sol[2], 0.0))
        c = np.array([cx, cy]) + m
        if not 5.0 <= R <= 60.0:
            continue
        gk = [int(X.off[n]) + j for n in cl for j in range(len(S["ways"][n]["P"]))]
        zr = float(np.mean([X.surf(k) for k in gk]))
        ri = R - S["ways"][cl[0]]["w"] / 2
        odd = float(np.abs(np.hypot(*(Q - c).T) - R).max()) > 0.1 * R        # no circle: the ground itself, behind the street's kerb
        if ri > 1.5 and not odd:
            _island(B, c, ri, zr - 0.03)
            n_isl += 1
            if ri > 5.0:
                for a in np.linspace(0, 2 * math.pi, 3, endpoint=False):
                    q = c + 0.35 * ri * np.array([math.cos(a + 0.4), math.sin(a + 0.4)])
                    B.extra_trees.append((float(q[0]), float(q[1]), 0.75))
        if not odd:
            _loop_ring_paint(B, c, R, set(cl))
        # entries: every non-ring street that ends on the ring
        for n, w in enumerate(S["ways"]):
            if w.get("ring"):
                continue
            P = w["P"]
            for end in (0, len(P) - 1):
                if abs(math.hypot(*(P[end] - c)) - R) > w["w"] / 2 + 3.5:
                    continue
                if w.get("oneway") and end == 0:
                    continue                               # an exit
                step = 1 if end == 0 else -1
                mm = end
                while 0 <= mm + step < len(P) and math.hypot(*(P[mm] - c)) < R + RING_HALF + 1.0:
                    mm += step
                pm = P[mm]
                t_in = c - pm
                t_in /= max(np.linalg.norm(t_in), 1e-9)
                right = np.array([t_in[1], -t_in[0]])
                half = w["w"] / 2
                z = X.zf(int(X.off[n]) + mm)
                u = (0.1 if not w.get("oneway") else -half + 0.3) if not odd else half     # (an odd ring has the street's own lines)
                while u + 0.5 <= half - 0.15:
                    _bar(B, pm, t_in, -0.15, 0.15, -(u + 0.5), -u, z)
                    u += 1.0
                q = pm + right * (half + 0.9) - t_in * 0.6
                if B.road_dist(float(q[0]), float(q[1])) > B.hw + 0.3:
                    sign(B, q, -t_in, ["det_sg_yield", "det_sg_r_roundabout"], h_top=2.6, size=0.6)
                n_entry += 1
    B.notes["roundabout_islands"] = n_isl
    B.notes["roundabout_entries"] = n_entry


RING_HALF = 3.5


def _loop_ring_paint(B, c, R, ring_ways):
    """the ring's edge lines along the part of a roundabout the loop road runs round (its asphalt there has no lines):
    inner line by the island all along, outer line broken at every arm and where the loop itself comes in / goes
    out - the same lines streets.paint draws on the rest of the ring"""
    import streets as ST
    n_pts = max(48, int(2 * math.pi * R / 1.0))
    a = np.linspace(0, 2 * math.pi, n_pts, endpoint=False)
    dirs = np.c_[np.cos(a), np.sin(a)]
    tng = np.c_[-np.sin(a), np.cos(a)]
    drawn = 0
    for r_, outer in ((R - (RING_HALF - 0.3), False), (R + (RING_HALF - 0.3), True)):
        Q = c + dirs * r_
        near = [B.nearest(float(q[0]), float(q[1])) for q in Q]
        on_loop = np.array([d_ < B.hw_at(i_) + 0.2 for i_, d_ in near])
        rad_ok = np.array([abs(math.hypot(B.cx[i_] - c[0], B.cy[i_] - c[1]) - R) < 1.0 for i_, _ in near])
        ok = on_loop & rad_ok                                 # the loop runs round the ring here
        if outer:
            ok &= ~ST.other_cover(B.S, Q, ring_ways, 0.3)      # an arm joins
        z = np.array([B.cz[i_] for i_, _ in near]) + 0.012
        V, F, UV = [], [], []
        for j in range(n_pts):
            j2 = (j + 1) % n_pts
            if not (ok[j] and ok[j2]):
                continue
            b0 = len(V)
            for jj in (j, j2):
                p0, p1 = Q[jj] - dirs[jj] * 0.075, Q[jj] + dirs[jj] * 0.075
                V += [(p0[0], p0[1], z[jj]), (p1[0], p1[1], z[jj])]
                UV += [(0.0, jj * 0.1), (1.0, jj * 0.1)]
            F += [[b0, b0 + 1, b0 + 3], [b0, b0 + 3, b0 + 2]]
            drawn += 1
        if F:
            V, F = np.array(V), np.array(F)
            p0, p1, p2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
            dn = np.cross(p1 - p0, p2 - p0)[:, 2] < 0
            F[dn] = F[dn][:, [0, 2, 1]]
            B.g.add("det_paint", V, F, UV, "vis")
    B.notes["loop_ring_paint_m"] = B.notes.get("loop_ring_paint_m", 0) + drawn


def _island(B, c, ri, z, slope=(0.0, 0.0)):
    """kerb and domed lawn; slope: the ring's plane (a level island stuck out of a sloping ring on one side and the
    ground came through its lawn on the other)"""
    m = max(48, int(2 * math.pi * ri / 0.5))
    an = np.linspace(0, 2 * math.pi, m, endpoint=False)

    def zat(px, py):
        return z + slope[0] * (px - c[0]) + slope[1] * (py - c[1])
    Vk, Fk, Uk = [], [], []
    for k in range(m + 1):                                     # kerb face (shared corners: shaded round, not in facets)
        q = an[k % m]
        px, py = c[0] + ri * math.cos(q), c[1] + ri * math.sin(q)
        Vk += [(px, py, zat(px, py) - 0.35), (px, py, zat(px, py) + 0.16)]
        Uk += [(k * 0.25, -0.16), (k * 0.25, 0.2)]
        if k < m:
            Fk += [[2 * k, 2 * k + 2, 2 * k + 3], [2 * k, 2 * k + 3, 2 * k + 1]]
    B.g.add("det_concrete", np.array(Vk), np.array(Fk), np.array(Uk), "phys")
    rings_ = [(ri, 0.16), (ri - 0.4, 0.16), (ri * 0.6, 0.16 + min(0.7, ri * 0.05)), (0.0, 0.16 + min(1.0, ri * 0.07))]
    Vt, UVt, Ft = [], [], []
    for r, h in rings_[:-1]:
        for q in an:
            px, py = c[0] + r * math.cos(q), c[1] + r * math.sin(q)
            Vt.append((px, py, zat(px, py) + h))
            UVt.append((px / 3.0, py / 3.0))
    Vt.append((c[0], c[1], z + rings_[-1][1]))
    UVt.append((c[0] / 3.0, c[1] / 3.0))
    for j in range(len(rings_) - 2):
        for k in range(m):
            a0, a1 = j * m + k, j * m + (k + 1) % m
            b0, b1 = a0 + m, a1 + m
            Ft += [[a0, a1, b1], [a0, b1, b0]]
    top = len(Vt) - 1
    j = len(rings_) - 2
    for k in range(m):
        Ft.append([j * m + k, j * m + (k + 1) % m, top])
    Ft = np.array(Ft)
    B.g.add("det_concrete", Vt, Ft[:2 * m], UVt)
    B.g.add("det_lawn", Vt, Ft[2 * m:], UVt)


# ------------------------------------------------------------------ shops
SHOP_AMENITY = ("restaurant", "cafe", "bank", "pharmacy", "fast_food", "pub", "bar", "post_office", "ice_cream")


def shopfronts(B, shops, buildings):
    """shops: [(x, y, tags)], buildings: [poly]. Glass front + name board on the street side of the building"""
    import landmarks as LM
    import detail_build as DB
    if not shops or not buildings:
        return
    cen = np.array([np.asarray(P).mean(0) for P in buildings])
    per_edge = {}
    for px, py, t in shops:
        d = np.hypot(cen[:, 0] - px, cen[:, 1] - py)
        best = None
        for bi in np.argsort(d)[:6]:
            P = np.asarray(buildings[bi], float)
            if DB.points_in_poly(np.array([px]), np.array([py]), P)[0]:
                best = bi
                break
            if d[bi] < 25.0 and best is None:
                best = bi
        if best is None:
            continue
        P = LM._ccw(np.asarray(buildings[best], float))
        if abs(DB.poly_area(P)) < 40.0:
            continue
        k, _ = LM.facing_edge(B, P)
        per_edge.setdefault((int(best), k), []).append(t)
    n = 0
    for (bi, k), lst in per_edge.items():
        P = LM._ccw(np.asarray(buildings[bi], float))
        p0, p1 = P[k], P[(k + 1) % len(P)]
        e = p1 - p0
        L = float(np.hypot(*e))
        if L < 3.0:
            continue
        dirn = e / L
        out = np.array([dirn[1], -dirn[0]])
        zg = np.median([B.ground(float(q[0]), float(q[1])) for q in P])
        floor = float(zg) + 0.15
        cnt = min(len(lst), max(1, int(L // 4.0)))
        seg = L / cnt
        for j, t in enumerate(lst[:cnt]):
            label = t.get("brand") or t.get("name") or TYPE_LABEL.get(t.get("shop") or t.get("amenity"), "Üzlet")
            label = label[:28]
            s = _slot(label, t.get("brand") or t.get("name") or label, salt=j)
            mid = p0 + dirn * (seg * (j + 0.5))
            w_ = min(seg - 0.6, 5.0)
            a, b = mid - dirn * w_ / 2 + out * 0.06, mid + dirn * w_ / 2 + out * 0.06
            B.g.quad("det_glass", (a[0], a[1], floor), (b[0], b[1], floor), (b[0], b[1], floor + 2.4), (a[0], a[1], floor + 2.4))
            if s is not None:
                ws = min(seg - 0.4, 4.6)
                a, b = mid - dirn * ws / 2 + out * 0.12, mid + dirn * ws / 2 + out * 0.12
                B.g.quad("det_shopatlas", (a[0], a[1], floor + 2.6), (b[0], b[1], floor + 2.6),
                         (b[0], b[1], floor + 3.25), (a[0], a[1], floor + 3.25), uv=_slot_uv(s))
            n += 1
    B.notes["shopfronts"] = n


# ------------------------------------------------------------------ life along the streets
def street_parking(B, X, buildings_apart, rng, cap=70):
    import cars
    S = B.S
    sidx = B.sidx
    ap = np.array(buildings_apart) if len(buildings_apart) else np.zeros((0, 2))
    n = 0
    order = rng.permutation(len(S["ways"]))
    for wi in order:
        w = S["ways"][wi]
        if w.get("ring") or not w.get("town") or w["cls"] not in ("residential", "tertiary", "unclassified",
                                                                    "living_street", "secondary", "service"):
            continue
        P = w["P"]
        if len(P) < 8:
            continue
        tng = np.gradient(P, axis=0)
        tng /= np.maximum(np.linalg.norm(tng, axis=1, keepdims=True), 1e-9)
        nrm = np.c_[-tng[:, 1], tng[:, 0]]
        for k in range(3, len(P) - 3, 2):
            near_ap = len(ap) and np.hypot(ap[:, 0] - P[k, 0], ap[:, 1] - P[k, 1]).min() < 45.0
            # (only a few, mostly by the blocks of flats: the kerb sides are footpaths)
            p_ = 0.035 if near_ap else (0.012 if w["cls"] == "service" else 0.004)
            if w["cls"] in ("secondary", "tertiary"):
                continue
            if rng.random() > p_:
                continue
            side = -1.0 if rng.random() < 0.7 else 1.0              # mostly on the right
            q = P[k] + nrm[k] * side * (w["w"] / 2 + (1.15 if S.get("net") is not None else 0.9))
            if sidx.edge_dist(float(q[0]), float(q[1])) < 0.6:
                continue                                           # another street there (junction)
            if S.get("net") is not None:                           # the whole car off the asphalt (rounded corners too)
                import roadnet as NET
                cs_ = np.array([q + tng[k] * a_ * 2.4 + nrm[k] * b_ * 0.95 for a_ in (-1, 0, 1) for b_ in (-1, 1)])
                if (NET.field_at(S, cs_) < 0.0).any():
                    continue
            if B.nearest(float(q[0]), float(q[1]))[1] < B.hw + 2.0:
                continue
            if any(abs(B.ground(float(q[0]), float(q[1])) - B.ground(float(r[0]), float(r[1]))) > 0.6
                   for r in (q + tng[k] * 2.0, q - tng[k] * 2.0)):
                continue
            yaw = math.atan2(tng[k, 1], tng[k, 0]) + (math.pi if side > 0 else 0.0)
            cars.car(B, q, yaw, str(rng.choice(["hatch", "hatch", "hatch", "sedan", "estate", "suv"])), int(rng.integers(cars.N_COL)))
            n += 1
            if n >= cap:
                B.notes["street_parked_cars"] = n
                return
    B.notes["street_parked_cars"] = n


def avenue_trees(B, X, rng, every=13.0):
    S = B.S
    sidx = B.sidx
    n = 0
    for w in S["ways"]:
        if w.get("ring") or w["cls"] not in ("primary", "secondary", "tertiary") or not w.get("town"):
            continue
        P = w["P"]
        tng = np.gradient(P, axis=0)
        tng /= np.maximum(np.linalg.norm(tng, axis=1, keepdims=True), 1e-9)
        nrm = np.c_[-tng[:, 1], tng[:, 0]]
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        for s in np.arange(every / 2, L[-1], every):
            k = int(min(np.searchsorted(L, s), len(P) - 1))
            for side in (-1.0, 1.0):
                if rng.random() > 0.55:
                    continue
                q = P[k] + nrm[k] * side * (w["w"] / 2 + (2.6 if S.get("net") is not None else 0.55))      # behind the footpath
                i_, d_ = B.nearest(float(q[0]), float(q[1]))
                if sidx.edge_dist(float(q[0]), float(q[1])) < 0.4 or d_ < B.hw_at(i_) + 1.5:
                    continue
                B.extra_trees.append((float(q[0]), float(q[1]), float(rng.uniform(0.6, 0.85))))
                n += 1
    B.notes["avenue_trees"] = n


def parks(B, polys, rng, every=9.0):
    import detail_build as DB
    n = 0
    for P in polys:
        P = np.asarray(P, float)
        x0, y0 = P.min(0)
        x1, y1 = P.max(0)
        gx, gy = np.meshgrid(np.arange(x0 + every / 2, x1, every), np.arange(y0 + every / 2, y1, every))
        G = np.c_[gx.ravel(), gy.ravel()] + rng.uniform(-every * 0.35, every * 0.35, (gx.size, 2))
        if not len(G):
            continue
        G = G[DB.points_in_poly(G[:, 0], G[:, 1], P)]
        for q in G:
            if rng.random() > 0.45:
                continue
            if B.road_dist(float(q[0]), float(q[1])) < B.hw + 2.5:
                continue
            B.extra_trees.append((float(q[0]), float(q[1]), float(rng.uniform(0.7, 1.0))))
            n += 1
    B.notes["park_trees"] = n


def bus_stops(B, X, stops, rng):
    """OSM bus stops on the town streets (the loop's own are detail_build.bus_stops): the blue sign on a pole at the
    kerb, and a glass shelter where OSM says so (or at every other stop in the towns)"""
    S = B.S
    n_s = n_sh = 0
    for px, py, t in stops:
        if B.nearest(px, py)[1] < B.hw + 20.0:
            continue
        k, d = B.sidx.query(px, py, 2)
        if k is None or d > 25.0:
            continue
        tng, nrm = X.frame(k)
        c = X.xy(k)
        half = float(S["shw"][k])
        side = 1.0 if (np.array([px, py]) - c) @ nrm >= 0 else -1.0
        face = tng * side
        p = c + nrm * side * (half + 0.9)
        if B.sidx.edge_dist(float(p[0]), float(p[1])) < 0.5:
            continue
        sign(B, p, face, ["det_busstop"], h_top=2.5, size=0.55)
        n_s += 1
        if t.get("shelter") == "yes" or (t.get("shelter") != "no" and X.way(k).get("town") and rng.random() < 0.5):
            q = c + nrm * side * (half + 2.9)
            if B.sidx.edge_dist(float(q[0]), float(q[1])) < 1.2:
                continue
            zg = B.ground(float(q[0]), float(q[1]))
            yaw = math.atan2(tng[1], tng[0])
            back = q + nrm * side * 0.7
            a_, b_ = back - tng * 1.8, back + tng * 1.8
            # back wall: glass both ways
            B.g.quad("det_glass", (a_[0], a_[1], zg + 0.15), (b_[0], b_[1], zg + 0.15), (b_[0], b_[1], zg + 2.3),
                     (a_[0], a_[1], zg + 2.3), double=True)
            for e_ in (a_, b_):                                    # side panels
                f_ = e_ - nrm * side * 1.3
                B.g.quad("det_glass", (e_[0], e_[1], zg + 0.15), (f_[0], f_[1], zg + 0.15), (f_[0], f_[1], zg + 2.3),
                         (e_[0], e_[1], zg + 2.3), double=True)
                B.g.box("det_metal", (e_[0], e_[1], zg - 0.2), (0.08, 0.08, 2.6), uv_full=True)
                B.g.box("det_metal", (f_[0], f_[1], zg - 0.2), (0.08, 0.08, 2.6), uv_full=True)
            m_ = q + nrm * side * 0.05
            B.g.box("det_roof_grey", (m_[0], m_[1], zg + 2.35), (4.0, 1.7, 0.1), yaw=yaw, tile=2.0)
            B.g.box("det_wood", (back[0] - nrm[0] * side * 0.35, back[1] - nrm[1] * side * 0.35, zg + 0.45),
                    (2.8, 0.35, 0.06), yaw=yaw, tile=1.0)                       # bench
            n_sh += 1
    B.notes["street_bus_stops"] = n_s
    B.notes["street_bus_shelters"] = n_sh


# ------------------------------------------------------------------ entry
def build(B, elements, area_elements, to_local, buildings):
    """B: DetailBuilder with open streets (B.S). buildings: [dict(poly, tags)]"""
    if B.S is None or not B.S["ways"]:
        return
    rng = np.random.default_rng(77)
    X = _St(B)
    keys = getattr(B, "mly_sign_keys", None)
    if keys is None:
        B.mly_sign_keys = keys = []
    for k in SIGN_KEYS:
        if k not in keys:
            keys.append(k)
    sidx = B.sidx

    def node_xy(e):
        x_, y_ = to_local(np.array([e["lon"]]), np.array([e["lat"]]))
        return float(x_[0]), float(y_[0])
    src = area_elements or elements
    cross, stops, sigs, shops, park_polys, bus = [], [], [], [], [], []
    seen = set()
    for e in src:
        t = e.get("tags", {})
        if e["type"] == "node":
            hw_ = t.get("highway")
            if hw_ not in ("crossing", "stop", "traffic_signals", "bus_stop") and not (
                    "shop" in t or t.get("amenity") in SHOP_AMENITY):
                continue
            p = node_xy(e)
            k, d = sidx.query(p[0], p[1], 2)
            if k is None or d > 60.0:
                continue
            if hw_ == "crossing" and t.get("crossing") not in ("unmarked", "no"):
                cross.append(p)
            elif hw_ == "stop":
                stops.append(p)
            elif hw_ == "traffic_signals":
                sigs.append(p)
            elif hw_ == "bus_stop":
                if e["id"] not in seen:
                    seen.add(e["id"])
                    bus.append((p[0], p[1], t))
            elif e["id"] not in seen:
                seen.add(e["id"])
                shops.append((p[0], p[1], t))
        elif e["type"] == "way" and t.get("leisure") == "park" and e.get("geometry"):
            g = e["geometry"]
            x_, y_ = to_local(np.array([q["lon"] for q in g]), np.array([q["lat"] for q in g]))
            if len(x_) >= 4:
                Pp = np.c_[x_, y_]
                k, d = sidx.query(float(Pp[:, 0].mean()), float(Pp[:, 1].mean()), 4)
                if k is not None and d < 120.0:
                    park_polys.append(Pp)
    zebras(B, X, cross)
    junction_lines(B, X, stops)
    signals(B, X, sigs)
    rings(B, X)
    polys = [b["poly"] for b in buildings]
    shopfronts(B, shops, polys)
    apart = [np.asarray(b["poly"]).mean(0) for b in buildings if b["tags"].get("building") == "apartments"]
    street_parking(B, X, apart, rng)
    avenue_trees(B, X, rng)
    parks(B, park_polys, rng)
    bus_stops(B, X, bus, rng)
