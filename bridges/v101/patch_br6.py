def sub(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:80])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8").write(s)

sub("build_track.py", [
('''            q_, d_ = nearest_many(kd_nd, np.asarray(P_, float)[m_])
            pi_, pd_ = pi_.copy(), pd_.copy()
            pi_[m_], pd_[m_] = nd_idx[q_], d_''',
'''            # (the flat road only: the lifted road at a span's ends would take the ground in front of its abutments)
            q_, d_ = nearest_many(kd_fl, np.asarray(P_, float)[m_])
            pi_, pd_ = pi_.copy(), pd_.copy()
            pi_[m_], pd_[m_] = fl_idx[q_], d_'''),
('''        edges = [(i, (i + 1) % N) for i in range(N)] + [(N + i, N + (i + 1) % N) for i in range(N)]
''', '''        # (v101: no road edge in the ground under a loop deck span: it cut the road below and left holes at its edge)
        edges = [(o_ + i, o_ + (i + 1) % N) for o_ in (0, N) for i in range(N) if not (loop_deck[i] and loop_deck[(i + 1) % N])]
'''),
('''    all_b = (first[tri] < nB).all(axis=1) & (first[tri] >= 0).all(axis=1)
''', '''    all_b = (first[tri] < nB).all(axis=1) & (first[tri] >= 0).all(axis=1)
    if loop_deck.any():
        all_b &= ~(loop_deck[first[tri] % N] & (first[tri] >= 0) & (first[tri] < nB)).any(axis=1)
'''),
])
sub("detail_build.py", [
('''        for f in np.arange(0, 1, 1.0 / max(1, int(np.ceil(seg.max())))):
            X = self.cx + (self.cx[nxt] - self.cx) * f''',
'''        # v101: not the loop's own bridge spans (+ 4 samples at their ends): their girders, piers and abutments were cut
        keep_ = np.ones(n, bool)
        for d_ in ((self.c.get("streets") or {}).get("loop_decks") or ()):
            keep_[(np.asarray(d_["span"], int)[:, None] + np.arange(-4, 5)[None]).ravel() % n] = False
        hw = np.where(keep_, hw, 0.0)
        for f in np.arange(0, 1, 1.0 / max(1, int(np.ceil(seg.max())))):
            X = self.cx + (self.cx[nxt] - self.cx) * f'''),
('''            add(X, Y, Z, self.tx, self.ty, hw)
''', '''            add(X[keep_], Y[keep_], Z[keep_], self.tx[keep_], self.ty[keep_], hw[keep_])
'''),
('''        x0, y0 = self.off_asphalt(x0, y0)                     # (a side road's mouth: not on its asphalt)
        zg = self.ground(x0, y0)
        zb = zg + z_bottom
''', '''        x0, y0 = self.off_asphalt(x0, y0)                     # (a side road's mouth: not on its asphalt)
        self.__dict__.setdefault("_boards", []).append((x0, y0, w, mat_front, face))
        zg = self.ground(x0, y0)
        zb = zg + z_bottom
'''),
('''                self.board("det_sg_" + key, back, k, lat, face, w_, h_, zb_, posts=1)
''', '''                k = self.board_spot("det_sg_" + key, k, lat, face, w_)
                if k is None:
                    self.notes["mly_signs_on_others_dropped"] = self.notes.get("mly_signs_on_others_dropped", 0) + 1
                    continue
                self.board("det_sg_" + key, back, k, lat, face, w_, h_, zb_, posts=1)
'''),
('''    def village_signs(self):
''', '''    def board_spot(self, mat, k, lateral, face, w):
        """v101: the loop sample nearest to k where a board does not stand in or right behind another one (the
        detections of several signs of one junction all land on the same few metres of verge: three boards on one
        post by Burger King); None if the same sign stands there already or there is no room within 24 m"""
        step = float(self.c["step"])
        old = self.__dict__.setdefault("_boards", [])
        deck = getattr(self, "_deck_ix", None)
        if deck is None:
            deck = self._deck_ix = {int(i) for d in ((self.c.get("streets") or {}).get("loop_decks") or ()) for i in d["span"]}
        chev = "chev" in mat

        def at(j):
            la = lateral - math.copysign(self.hw - self.hw_at(j), lateral)
            return self.off_asphalt(self.cx[j] + self.nx[j] * la, self.cy[j] + self.ny[j] * la)
        x, y = at(k)
        near = [b for b in old if abs(b[0] - x) < 60.0 and abs(b[1] - y) < 60.0]
        if not chev and any(b[3] == mat and b[4] == face and math.hypot(b[0] - x, b[1] - y) < 25.0 for b in near):
            return None
        for m in (0, -3, 3, -6, 6, -9, 9, -12, 12, -16, 16, -20, 20, -24, 24):
            j = (k + int(round(m / step))) % self.N
            if j in deck:
                continue
            x, y = at(j)
            if all(math.hypot(b[0] - x, b[1] - y) >= (3.0 if chev and "chev" in b[3] else 5.0 + 2.0 * max(b[2], w, 1.0) - 2.0)
                   for b in near):
                return j
        return None

    def village_signs(self):
'''),
])
print("ok")
