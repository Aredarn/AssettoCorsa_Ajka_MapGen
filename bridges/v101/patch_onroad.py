def rep(f, pairs, after=None):
    s = open(f, encoding="utf-8").read()
    head = ""
    if after:
        i = s.index(after); head, s = s[:i], s[i:]
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:90])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8", newline="\n").write(head + s)

# ---- two decks side by side share their middle
rep("bridges_auto.py", [('''def build(B, S, rail=None):
    import roadnet as NET
''', '''def _twin(S, d, C, N, zs, hw, sg, base):
    """v101: how wide the kerb strip can be on side sg of deck d, and how much narrower its asphalt: a second deck close beside
    it at the same height (the two carriageways of road 8, of Veszprem's ring) had its kerb, rails and wing walls
    standing on this one's lane. -> (strip width per sample, the asphalt's loss per sample)"""
    eo, cut = np.full(len(C), EDGE), np.zeros(len(C))
    for o in S.get("decks") or ():
        if o is d or o.get("z") is None:
            continue
        P, zo = np.asarray(o["P"], float), np.asarray(o["z"], float)
        if np.hypot(*(P.mean(0) - C.mean(0))) > 400.0:
            continue
        for k in range(len(C)):
            best = None
            for j in range(len(P) - 1):
                u = P[j + 1] - P[j]
                t = float(np.clip((C[k] - P[j]) @ u / max(float(u @ u), 1e-9), 0, 1))
                q = P[j] + t * u
                r = float(np.hypot(*(q - C[k])))
                if best is None or r < best[0]:
                    best = (r, q, zo[j] + (zo[j + 1] - zo[j]) * t - base)
            r, q, z = best
            if (q - C[k]) @ N[k] * sg <= 0.5 * r or abs(z - zs[k]) > 1.5:
                continue
            g = r - hw[k] - o["w"] / 2                        # (from asphalt to asphalt)
            if g < 2 * EDGE:
                eo[k] = min(eo[k], max(0.2, g / 2 - 0.02))
                cut[k] = max(cut[k], min(0.22 - g / 2, hw[k] * 0.3), 0.0)
    if (eo < EDGE).any():                                       # (no notch where the other one ends a little earlier)
        eo = np.array([eo[max(0, k - 2):k + 3].min() for k in range(len(eo))])
        cut = np.array([cut[max(0, k - 2):k + 3].max() for k in range(len(cut))])
    return eo, cut


def build(B, S, rail=None):
    import roadnet as NET
'''), ('''        he, se = np.r_[hw[0], hw, hw[-1]], np.r_[0.0, s + 1.2, s[-1] + 2.4]
        for a, b in ((1.0, 0.5), (0.5, 0.0), (0.0, -0.5), (-0.5, -1.0)):
            _strip(g, NET.MAT, Ce + Ne * (he * a)[:, None], Ce + Ne * (he * b)[:, None], ze, ze, se, "road",
                   world=NET.TEX_M, up=True)
''', '''        tw = {sg: _twin(S, d, C, N, zs, hw, sg, base) for sg in (1.0, -1.0)}
        hs = {sg: hw - tw[sg][1] for sg in (1.0, -1.0)}
        if (tw[1.0][0] < EDGE).any() or (tw[-1.0][0] < EDGE).any():
            B.notes["twin_decks"] = B.notes.get("twin_decks", 0) + 1
        se = np.r_[0.0, s + 1.2, s[-1] + 2.4]
        he = {sg: np.r_[hs[sg][0], hs[sg], hs[sg][-1]] for sg in (1.0, -1.0)}
        for a, b, sg in ((1.0, 0.5, 1.0), (0.5, 0.0, 1.0), (0.0, -0.5, -1.0), (-0.5, -1.0, -1.0)):
            _strip(g, NET.MAT, Ce + Ne * (he[sg] * a)[:, None], Ce + Ne * (he[sg] * b)[:, None], ze, ze, se, "road",
                   world=NET.TEX_M, up=True)
'''), ('''            _paint(g, C, N, zs, s, hw - 0.25, 0.12)
            _paint(g, C, N, zs, s, 0.25 - hw, 0.12)
''', '''            _paint(g, C, N, zs, s, hs[1.0] - 0.25, 0.12)
            _paint(g, C, N, zs, s, 0.25 - hs[-1.0], 0.12)
'''), ('''                _paint(g, C, N, zs, s, hw * (2.0 * q / nl - 1.0), 0.12, None if nl == 4 and q == 2 else (3.0, 6.0))
''', '''                _paint(g, C, N, zs, s, (hs[1.0] + hs[-1.0]) * q / nl - hs[-1.0], 0.12, None if nl == 4 and q == 2 else (3.0, 6.0))
'''), ('''        for sg in (1.0, -1.0):
            def at(o):
                return C + N * (sg * (hw + o))[:, None]
            e0, e1 = at(0.0), at(EDGE)
''', '''        for sg in (1.0, -1.0):
            eo = tw[sg][0]

            def at(o):
                return C + N * (sg * (hs[sg] + o))[:, None]
            e0, e1 = at(0.0), at(eo)
'''), ('''            _rail_w(g, at(0.32), N * sg, zs + 0.1)
            rp = at(EDGE - 0.12)                                                              # railing
''', '''            _rail_w(g, at(np.minimum(0.32, eo - 0.02)), N * sg, zs + 0.1)
            if (eo < EDGE - 0.1).any():                        # (no railing for walkers between two carriageways)
                continue
            rp = at(EDGE - 0.12)                                                              # railing
'''), ('''                zq = min(zq, zs[k] - 2.0)
                g.box("det_concrete", (q[0], q[1], zq), (5.6, 0.35, zs[k] + 0.1 - zq), yaw=yaw, tile=3.0, group="phys")
''', '''                zq = min(zq, zs[k] - 2.0)
                # (v101: its top under the asphalt where a carriageway runs there: the other deck's, a junction's mouth)
                low = tw[float(a)][0][k] < EDGE - 0.05 or \\
                    (NET.field_at(S, np.array([q + t * sg * m_ for m_ in (-2.5, 0.0, 2.5)])) < 0.4).any()
                g.box("det_concrete", (q[0], q[1], zq), (5.6, 0.35, zs[k] + (-0.3 if low else 0.1) - zq), yaw=yaw, tile=3.0, group="phys")
''')], after="def build(B, S, rail=None):")

# ---- wires, poles, lamps
s = open("detail_build.py", encoding="utf-8").read()
a = s.index("    def wire_blocked(self, pts):"); b = s.index("    def wire_span(self, a, b, h, offs, max_span):")
s = s[:a] + '''    def _decks(self):
        """(x, y, height, half width, normal) along every bridge deck that carries a road: the loop's own and the streets'"""
        D = getattr(self, "_deck_pts", None)
        if D is None:
            rows = []
            hwa = np.asarray(self.hwv if self.hwv is not None else np.full(self.N, self.hw), float)
            for d in ((self.c.get("streets") or {}).get("loop_decks") or ()):
                for i in np.asarray(d["span"], int):
                    rows.append((self.cx[i], self.cy[i], self.cz[i], hwa[i], self.nx[i], self.ny[i]))
            zb = float(self.c.get("base", 0.0))
            for d in (self.S or {}).get("decks") or ():
                if d.get("z") is None:
                    continue
                P = np.asarray(d["P"], float)
                L = np.r_[0.0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
                t = np.linspace(0.0, L[-1], int(L[-1]) + 2)
                Q = np.c_[np.interp(t, L, P[:, 0]), np.interp(t, L, P[:, 1])]
                T = np.gradient(Q, axis=0)
                T /= np.maximum(np.hypot(*T.T), 1e-9)[:, None]
                rows += list(zip(Q[:, 0], Q[:, 1], np.interp(t, L, d["z"]) - zb, np.full(len(t), d["w"] / 2), -T[:, 1], T[:, 0]))
            D = self._deck_pts = np.array(rows, float).reshape(-1, 6)
        return D

    def on_a_deck(self, x, y, margin=0.9):
        """v101: the height of the bridge deck over (or at) this spot, None if there is none"""
        D = self._decks()
        if not len(D):
            return None
        m = np.hypot(D[:, 0] - x, D[:, 1] - y) < D[:, 3] + margin
        return float(D[m, 2].max()) if m.any() else None

    def post_room(self, x, y, top):
        """v101: can a post `top` m high stand here? Not under a bridge it would poke through, not at a deck's end, not on
        the asphalt of the loop or a street"""
        zd = self.on_a_deck(x, y)
        if zd is not None and self.ground(x, y) + top > zd - 1.4:
            return False
        if self.road_dist(x, y) - self.hw < 0.15:
            return False
        if self.S is not None and self.S.get("net"):
            import roadnet as RN_
            return float(RN_.field_at(self.S, np.array([[x, y]]))[0]) > 0.15
        return True

    def lamp_room(self, x, y, top=7.0):
        """v101: post_room, and no other lamp within 6 m (the photo detections see one lamp twice)"""
        old = self.__dict__.setdefault("_lamps", [])
        if not self.post_room(x, y, top) or any(abs(a - x) < 6.0 and math.hypot(a - x, b - y) < 6.0 for a, b in old):
            self.notes["lamps_on_road_or_double_dropped"] = self.notes.get("lamps_on_road_or_double_dropped", 0) + 1
            return False
        old.append((x, y))
        return True

    def wire_blocked(self, pts):
        """v101: True if a wire through these points passes less than 5 m over a deck (the loop's own bridge, a street's
        bridge) or less than 4.6 m over any other carriageway (a road raised on its bank)"""
        P = np.asarray(pts, float).reshape(-1, 3)
        D = self._decks()
        if len(D):
            m = np.hypot(D[None, :, 0] - P[:, None, 0], D[None, :, 1] - P[:, None, 1]) < D[None, :, 3] + 2.0
            if (m & (P[:, None, 2] < D[None, :, 2] + 5.0)).any():
                return True
        G = getattr(self, "_street_cells", None)
        if G is None:
            zb = float(self.c.get("base", 0.0))
            hwa = np.asarray(self.hwv if self.hwv is not None else np.full(self.N, self.hw), float)
            R = [np.c_[self.cx, self.cy, self.cz, hwa]]
            for w in ((self.S or {}).get("ways") or ()):
                if w.get("z") is not None and len(w["P"]) > 1 and w.get("cls") not in ("cycleway", "footway", "path", "pedestrian", "track"):
                    R.append(np.c_[np.asarray(w["P"], float), np.asarray(w["z"], float) - zb, np.full(len(w["P"]), w["w"] / 2)])
            R = np.vstack(R)
            c = np.floor(R[:, :2] / 12.0).astype(np.int64)
            o = np.lexsort((c[:, 1], c[:, 0]))
            R, c = R[o], c[o]
            br = np.r_[0, np.nonzero(np.any(np.diff(c, axis=0) != 0, axis=1))[0] + 1, len(c)]
            G = self._street_cells = {(int(c[i, 0]), int(c[i, 1])): R[i:j] for i, j in zip(br[:-1], br[1:])}
        for x, y, z in P:
            cx, cy = int(x // 12.0), int(y // 12.0)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    R = G.get((cx + dx, cy + dy))
                    if R is not None and ((np.hypot(R[:, 0] - x, R[:, 1] - y) < R[:, 3] + 0.3) & (R[:, 2] + 4.6 > z)).any():
                        return True
        return False

''' + s[b:]
def r(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:90])
    s = s.replace(a, b)
r('''        if self.wire_blocked([(x, y, z + 7.0)]):           # (v101: none through the loop's own bridge)
            self.notes''', '''        if not self.post_room(x, y, 9.4) or self.wire_blocked([(x, y, z + 7.0)]):           # (v101: none through a bridge, none on a road)
            self.notes''')
r('''                px, py = q_
                z = self.ground(px, py)
                vx, vy = self.cx[i] - px, self.cy[i] - py
''', '''                px, py = q_
                if not self.lamp_room(px, py):
                    continue
                z = self.ground(px, py)
                vx, vy = self.cx[i] - px, self.cy[i] - py
''')
r('''                qx, qy = q_
                z = self.ground(qx, qy)
                vx, vy = -nx * sd, -ny * sd
''', '''                qx, qy = q_
                if not self.lamp_room(qx, qy):
                    continue
                z = self.ground(qx, qy)
                vx, vy = -nx * sd, -ny * sd
''')
r('''            px, py = q_
            z = self.ground(px, py)
            yaw = math.atan2(self.ny[i], self.nx[i])
            self.g.box("det_metal", (px, py, z - 0.3), (0.16, 0.16, 8.3), yaw=yaw, uv_full=True)
''', '''            px, py = q_
            if not self.lamp_room(px, py, 8.0):
                continue
            z = self.ground(px, py)
            yaw = math.atan2(self.ny[i], self.nx[i])
            self.g.box("det_metal", (px, py, z - 0.3), (0.16, 0.16, 8.3), yaw=yaw, uv_full=True)
''')
# a post at a deck's end: straight out past the kerb strip
r('''                self.notes["posts_off_junction_asphalt"] = self.notes.get("posts_off_junction_asphalt", 0) + (1 if _ == 0 else 0)
        return px, py
''', '''                self.notes["posts_off_junction_asphalt"] = self.notes.get("posts_off_junction_asphalt", 0) + (1 if _ == 0 else 0)
        zd = self.on_a_deck(px, py, 0.85 + 0.3)                    # v101: at a deck's end the bank is as high as the deck
        if zd is not None and self.ground(px, py) > zd - 4.0:
            D = self._decks()
            k = int(np.argmin(np.hypot(D[:, 0] - px, D[:, 1] - py) - D[:, 3]))
            sg = 1.0 if (px - D[k, 0]) * D[k, 4] + (py - D[k, 1]) * D[k, 5] >= 0 else -1.0
            m = D[k, 3] + 0.85 + clear
            px, py = float(D[k, 0] + D[k, 4] * sg * m), float(D[k, 1] + D[k, 5] * sg * m)
        return px, py
''')
open("detail_build.py", "w", encoding="utf-8", newline="\n").write(s)

s = open("streets.py", encoding="utf-8").read()
r('''            if hasattr(B, "wire_blocked") and B.wire_blocked([(q[0], q[1], zg + 7.0)]):   # (v101: under the loop's bridge)
                B.notes["poles_under_a_deck_dropped"] = B.notes.get("poles_under_a_deck_dropped", 0) + 1
                continue
''', '''            if hasattr(B, "wire_blocked") and (not B.lamp_room(float(q[0]), float(q[1]), 8.6) or B.wire_blocked([(q[0], q[1], zg + 7.0)])):   # (v101: under a bridge, on a road)
                B.notes["poles_under_a_deck_dropped"] = B.notes.get("poles_under_a_deck_dropped", 0) + 1
                gone_.add(int(i_))
                continue
''')
r('''        for i_, (q, zg, nv, yaw, side) in enumerate(poles_):
''', '''        gone_ = set()
        for i_, (q, zg, nv, yaw, side) in enumerate(poles_):
''')
r('''        for a_, b_ in links_:
            n_span += _span(''', '''        for a_, b_ in links_:
            if int(a_) in gone_ or int(b_) in gone_:            # (v101: no wire to a pole that is not built)
                continue
            n_span += _span(''')
open("streets.py", "w", encoding="utf-8", newline="\n").write(s)

# ---- signals: one lamp lit per head
rep("city.py", [('''MATERIALS = ["det_shopatlas", "det_green_light", ''', '''MATERIALS = ["det_shopatlas", "det_sig_red", "det_sig_green", "det_sig_red_off", "det_sig_amber_off", "det_sig_green_off", '''),
('''    Image.new("RGB", (64, 64), (40, 230, 90)).save(os.path.join(tex_dir, "det_green_light_diff.png"))
''', '''    # v101 (the signals looked red and green at once, and the amber lens was the street lamps' own glass: it shone as a street
    # lamp at night): lit lamps have their own two materials (ext_config lights them), the others are dark lenses
    for k, c in (("red", (235, 28, 22)), ("green", (30, 225, 120)), ("red_off", (52, 14, 13)), ("amber_off", (54, 38, 10)),
                 ("green_off", (10, 40, 27))):
        Image.new("RGB", (64, 64), c).save(os.path.join(tex_dir, "det_sig_%s_diff.png" % k))
'''),
('''def _signal_head(B, p, z, face, lamps=("det_red_light", "det_lamp", "det_green_light"), plate=True):
    """a signal head with its bottom at z: dark housing, a black back plate (the big roads), round lamps with visors"""
''', '''def _signal_head(B, p, z, face, lamps=("red", "amber", "green"), plate=True, lit="red"):
    """a signal head with its bottom at z: dark housing, a black back plate (the big roads), round lamps with visors; only
    the lamp `lit` shines"""
    lamps = ["det_sig_" + k + ("" if k == lit else "_off") for k in lamps]
'''),
('''    for ap in apps:
        n, m, pm, t_in = ap["n"], ap["m"], ap["pm"], ap["t_in"]
        w = S["ways"][n]
''', '''    # v101: which way has green: at each junction the road of the highest rank (and the arm across from it), the others red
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
'''),
('''                        _signal_head(B, post + v * f, zg + 5.45, -t_in)
''', '''                        _signal_head(B, post + v * f, zg + 5.45, -t_in, lit=lit)
'''),
('''            _signal_head(B, post, zg + (2.75 if main or arm else 2.35), -t_in, plate=main or arm)
''', '''            _signal_head(B, post, zg + (2.75 if main or arm else 2.35), -t_in, plate=main or arm, lit=lit)
'''),
('''                _signal_head(B, q, zg + 2.35, -t_in, plate=True)
''', '''                _signal_head(B, q, zg + 2.35, -t_in, plate=True, lit=lit)
'''),
('''lamps=("det_red_light", "det_green_light"), plate=False)
''', '''lamps=("red", "green"), plate=False,
                         lit="red" if lit == "green" else "green")
''')])
rep("build_track.py", [('''DESCRIPTION = traffic signal lamps\\nMATERIALS = det_red_light\\n"
                    "KEY_0 = ksEmissive\\nVALUE_0 = 255, 30, 20, 0.02\\nVALUE_0_OFF = 0, 0, 0\\nCONDITION = NIGHT_SMOOTH\\n"
''', '''DESCRIPTION = traffic signals: the red lamp\\nMATERIALS = det_sig_red\\n"
                    "KEY_0 = ksEmissive\\nVALUE_0 = 255, 30, 20, 0.03\\nVALUE_0_OFF = 255, 30, 20, 0.012\\nCONDITION = NIGHT_SMOOTH\\n"
                    "\\n[MATERIAL_ADJUSTMENT_4]\\nACTIVE = 1\\nDESCRIPTION = traffic signals: the green lamp\\nMATERIALS = det_sig_green\\n"
                    "KEY_0 = ksEmissive\\nVALUE_0 = 30, 255, 140, 0.03\\nVALUE_0_OFF = 30, 255, 140, 0.012\\nCONDITION = NIGHT_SMOOTH\\n"
''')])
