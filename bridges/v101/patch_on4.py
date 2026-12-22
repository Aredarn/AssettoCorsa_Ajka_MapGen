def rep(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:90])
        s = s.replace(a, b)
    return s
W = {}
W["streets.py"] = rep("streets.py", [('''            q = P[k] + nrm[k] * side * (half + po)
            if idx.edge_dist(q[0], q[1]) < min(0.8, po - 0.15)''', '''            q = P[k] + nrm[k] * side * (half + po)
            if w.get("oneway") and hasattr(B, "in_median") and B.in_median(float(q[0]), float(q[1])):
                side = -side                           # v101: not between two carriageways: on the outer verge
                prev_pole = None
                q = P[k] + nrm[k] * side * (half + po)
                if B.in_median(float(q[0]), float(q[1])):
                    continue
            if idx.edge_dist(q[0], q[1]) < min(0.8, po - 0.15)''')])
W["detail_build.py"] = rep("detail_build.py", [('''                if on.any():
                    zmin = V[F][:, :, 2].min(axis=1)
                    bad = on & (zmin < road_z[pos] + 3.8)
''', '''                bad = on & (V[F][:, :, 2].min(axis=1) < road_z[pos] + 3.8)
                # v101: a guardrail's or fence's 4 m piece whose middle is beside the road but whose end hangs over a lane
                if mat.startswith(("det_metal", "det_wood", "det_fence", "det_delineator")):
                    T_ = V[F]
                    i_ = np.nonzero(~bad & (np.ptp(T_[:, :, :2], axis=1).max(1) > 1.2) & (np.ptp(T_[:, :, 2], axis=1) < 2.5))[0]
                    for u_, v_ in ((0.9, 0.05), (0.05, 0.9), (0.05, 0.05), (0.48, 0.48), (0.48, 0.04), (0.04, 0.48), (0.7, 0.2), (0.2, 0.7), (0.2, 0.1)):
                        p_ = T_[i_, 0] * (1 - u_ - v_) + T_[i_, 1] * u_ + T_[i_, 2] * v_
                        kk_ = (np.floor(p_[:, 0]).astype(np.int64) + 2 ** 20) * 2 ** 21 + (np.floor(p_[:, 1]).astype(np.int64) + 2 ** 20)
                        po_ = np.clip(np.searchsorted(road_k, kk_), 0, len(road_k) - 1)
                        bad[i_] |= (road_k[po_] == kk_) & (p_[:, 2] < road_z[po_] + 3.8) & (p_[:, 2] > road_z[po_] - 0.3)
                if bad.any():
'''), ('''                px, py = self.cx[i] + self.nx[i] * lat, self.cy[i] + self.ny[i] * lat
                zg = min(self.ground(px, py), self.cz[i]) - 0.15
''', '''                px, py = self.cx[i] + self.nx[i] * lat, self.cy[i] + self.ny[i] * lat
                if self.over_road(px, py):                   # (v101: where a slip road or the other carriageway joins)
                    continue
                zg = min(self.ground(px, py), self.cz[i]) - 0.15
'''), ('''                if w.get("z") is not None and len(w["P"]) > 1 and w.get("cls") not in ("cycleway", "footway", "path", "pedestrian", "track"):
                    R.append(np.c_[np.asarray(w["P"], float), np.asarray(w["z"], float) - zb, np.full(len(w["P"]), w["w"] / 2)])
''', '''                if w.get("z") is not None and len(w["P"]) > 1:
                    lo_ = 1.1 if w.get("cls") in ("cycleway", "footway", "path", "pedestrian", "track") else 0.0    # (3.5 m is enough there)
                    R.append(np.c_[np.asarray(w["P"], float), np.asarray(w["z"], float) - zb - lo_, np.full(len(w["P"]), w["w"] / 2)])
'''), ('''    def lamp_room(self, x, y, top=7.0):
        """v101: post_room, and no other lamp within 6 m (the photo detections see one lamp twice)"""
        old = self.__dict__.setdefault("_lamps", [])
        if not self.post_room(x, y, top) or any(''', '''    def lamp_room(self, x, y, top=7.0):
        """v101: post_room, not between two carriageways (Street View 2026: road 8 at road 73's bridge has them on the outer
        sides only), and no other lamp within 6 m (the photo detections see one lamp twice)"""
        old = self.__dict__.setdefault("_lamps", [])
        if not self.post_room(x, y, top) or self.in_median(x, y) or any('''),
('''    def wire_blocked(self, pts):
''', '''    def wire_blocked(self, pts, over=4.6):
'''), ('''(R[:, 2] + 4.6 > z)).any():''', '''(R[:, 2] + over > z)).any():'''), ('''or less than 4.6 m over any other carriageway''', '''or less than `over` m over any other carriageway''')])
W["touge.py"] = rep("touge.py", [('''                p = C[q] + nrm[q] * sd * (half + 0.9)
                g.box("det_delineator"''', '''                p = C[q] + nrm[q] * sd * (half + 0.9)
                if hasattr(B, "over_road") and B.over_road(float(p[0]), float(p[1])):
                    continue
                g.box("det_delineator"''')])
W["road_clear.py"] = rep("road_clear.py", [("for turn in range(3):", "for turn in range(5):"), ("if not drop or turn == 2:", "if not drop or turn == 4 or area == 0:")])
W["town_extras.py"] = rep("town_extras.py", [('''            A, C = att[k], att[k + 1]
''', '''            A, C = att[k], att[k + 1]
            # v101: the conductors at least 7 m over every road (a road raised on its bank under the line: 1.2 m were left): pulled
            # tighter where they hang too low
            pull = 1.0
            if hasattr(B, "wire_blocked") and A and C:
                a_, c_ = min(A, key=lambda q: q[2]), min(C, key=lambda q: q[2])
                m_ = int(span / 4.0) + 2
                for pull in (1.0, 0.8, 0.6, 0.45, 0.3, 0.2):
                    if not B.wire_blocked([(P[k, 0] + (P[k + 1, 0] - P[k, 0]) * f + ox_, P[k, 1] + (P[k + 1, 1] - P[k, 1]) * f + oy_,
                                            a_[2] + (c_[2] - a_[2]) * f - 4 * 0.028 * pull * span * f * (1 - f))
                                           for f in np.linspace(0, 1, m_) for ox_, oy_ in ((0.0, 0.0),)], over=7.0):
                        break
                else:
                    B.notes["hv_spans_low_over_a_road"] = B.notes.get("hv_spans_low_over_a_road", 0) + 1
                if pull < 1.0:
                    B.notes["hv_spans_pulled_up"] = B.notes.get("hv_spans_pulled_up", 0) + 1
'''), ('''                sag = 0.028 * span * (0.6 if j == len(A) - 1 else 1.0)
''', '''                sag = 0.028 * span * pull * (0.6 if j == len(A) - 1 else 1.0)
'''), ("B.ground(px, py) + (-0.08 if B.over_road(float(px), float(py)) else 0.07)", "B.ground(px, py) + (-0.15 if B.over_road(float(px), float(py)) else 0.07)"),
 ("B.ground(px, py) + (-0.08 if B.over_road(float(px), float(py)) else 0.08)", "B.ground(px, py) + (-0.15 if B.over_road(float(px), float(py)) else 0.08)")])
s = open("bridges_auto.py", encoding="utf-8").read()
i, j = s.index("def loop_decks(B, S"), s.index("def _twin(S, d")
h = s[i:j]
def r(a, b):
    global h
    assert h.count(a) == 1, (h.count(a), a[:80])
    h = h.replace(a, b)
r('''        for sg in (1.0, -1.0):
            def at(o):
                return C + N * (sg * (hw + o))[:, None]
            e1 = at(EDGE)
''', '''        def joined(p, z):
            """v101: a slip road's asphalt lies here at the deck's height (it joins while the loop is still on the deck, Burger
            King): no kerb, rail or wing wall across its lane"""
            p = np.asarray(p, float).reshape(-1, 2)
            if not S.get("net"):
                return np.zeros(len(p), bool)
            k_ = NET.field_at(S, p) < 0.25
            if k_.any():
                q_ = np.nonzero(k_)[0]
                k_[q_] = np.abs(np.asarray(NET.surface(S, p[q_])) - base - np.asarray(z, float).reshape(-1)[q_]) < 1.2
            return k_

        def side_runs(sg):
            sh = joined(C + N * (sg * (hw + 0.45))[:, None], zs) | joined(C + N * (sg * (hw + 0.1))[:, None], zs)
            sh = sh | np.r_[sh[1:], False] | np.r_[False, sh[:-1]] if sh.any() else sh
            q = 0
            while q < len(sh):
                if sh[q]:
                    q += 1
                    continue
                e = q
                while e + 1 < len(sh) and not sh[e + 1]:
                    e += 1
                if e > q:
                    yield slice(q, e + 1)
                q = e + 1
        full = (C, N, hw, zs, s)
        for sg, run in [(sg_, r_) for sg_ in (1.0, -1.0) for r_ in list(side_runs(sg_))]:
            C, N, hw, zs, s = (v_[run] for v_ in full)

            def at(o):
                return C + N * (sg * (hw + o))[:, None]
            e1 = at(EDGE)
''')
r('''        # (seen from below only: one face, its normal down)
''', '''        C, N, hw, zs, s = full
        # (seen from below only: one face, its normal down)
''')
r('''                g.box("det_concrete", (q[0], q[1], zq), (5.6, 0.35, zs[k] + 0.1 - zq), yaw=yaw, tile=3.0, group="phys")
''', '''                low = joined([q + t * sg * m_ for m_ in (-2.5, 0.0, 2.5)], np.full(3, zs[k])).any()
                g.box("det_concrete", (q[0], q[1], zq), (5.6, 0.35, zs[k] + (-0.3 if low else 0.1) - zq), yaw=yaw, tile=3.0, group="phys")
''')
r('''    g = B.g
    n = 0
''', '''    import roadnet as NET
    g = B.g
    base = float(B.c.get("base", 0.0))
    n = 0
''')
W["bridges_auto.py"] = s[:i] + h + s[j:]
import ast
for f, t in W.items(): ast.parse(t)
for f, t in W.items(): open(f, "w", encoding="utf-8", newline="\n").write(t); print("ok", f)
