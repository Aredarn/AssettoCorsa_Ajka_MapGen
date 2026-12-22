import ast
def rep(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:100]); s = s.replace(a, b)
    ast.parse(s); open(f, "w", encoding="utf-8", newline="\n").write(s); print("ok", f)
rep("touge.py", [('''def _rail(B, S, P, out, z=None):
    """W-beam along P, the road on the side opposite to `out`; collidable"""
    g = B.g
''', '''def _rail(B, S, P, out, z=None):
    """W-beam along P, the road on the side opposite to `out`; collidable"""
    g = B.g
    import mainroads as MR_
    if MR_.on() and S is not None and S.get("net") is not None and len(P) > 1:
        # v102: open where another street's asphalt joins (its end stood 1-8 m into the lane of a side or slip road)
        import roadnet as NET_
        P, out = np.asarray(P, float), np.asarray(out, float)
        bad = np.asarray(NET_.field_at(S, P)) < 0.12
        if bad.any():
            bad |= np.r_[bad[1:], False] | np.r_[False, bad[:-1]]
            n_, k_ = 0.0, 0
            while k_ < len(P):
                if bad[k_]:
                    k_ += 1
                    continue
                j_ = k_
                while j_ + 1 < len(P) and not bad[j_ + 1]:
                    j_ += 1
                if j_ - k_ >= 3:
                    n_ += _rail_run(B, P[k_:j_ + 1], out[k_:j_ + 1], None if z is None else np.asarray(z)[k_:j_ + 1])
                k_ = j_ + 1
            B.notes["rails_opened_at_side_roads"] = B.notes.get("rails_opened_at_side_roads", 0) + 1
            return n_
    return _rail_run(B, P, out, z)


def _rail_run(B, P, out, z=None):
    g = B.g
''')])
rep("build_track.py", [('''                            if not (tw_[i] and tw_[i + 1]) or in_rb[i] or in_rb[i + 1]:
                                continue
''', '''                            if not (tw_[i] and tw_[i + 1]) or in_rb[i] or in_rb[i + 1]:
                                continue
                            if mouth_[si_][i] or mouth_[si_][i + 1]:
                                continue
'''), ('''                    KV, KF, KU = [], [], []
                    for si_, side in enumerate((1.0, -1.0)):
''', '''                    KV, KF, KU = [], [], []
                    mouth_ = [np.zeros(N, bool), np.zeros(N, bool)]
                    if S_st and S_st.get("net") is not None:           # v102: not across the mouth of a side road (3-9 cm of kerb lay there)
                        import roadnet as _NETk
                        for si_, side in enumerate((1.0, -1.0)):
                            mouth_[si_] = np.asarray(_NETk.field_at(S_st, np.c_[x + side * nx * (hwv + 0.6), y + side * ny * (hwv + 0.6)])) < 0.0
                    for si_, side in enumerate((1.0, -1.0)):
''')])
s = open("detail_build.py", encoding="utf-8").read()
def r(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:100]); s = s.replace(a, b)
# houses: the asphalt's rounded corners count too
r('''        """smallest (distance to the road - (hw + mg)) over the outline Q, sampled every 1 m, and its point"""
        best, bp = 1e9, None
''', '''        """smallest (distance to the road - (hw + mg)) over the outline Q, sampled every 1 m, and its point"""
        best, bp = 1e9, None
        if self.kerb_net():
            import roadnet as NETm_
            A_ = np.vstack([Q[k_] + (Q[(k_ + 1) % len(Q)] - Q[k_]) * np.linspace(0, 1, max(2, int(np.hypot(*(Q[(k_ + 1) % len(Q)] - Q[k_])))))[:, None] for k_ in range(len(Q))])
            f_ = np.asarray(NETm_.field_at(self.S, A_)) - mg
            best, bp = float(f_.min()), A_[int(f_.argmin())]
''')
r('''    def _margin(self, Q, mg):
''', '''    def kerb_net(self):
        """v102: ask the one-piece road network's outline (its rounded corners are wider than the streets' own widths) for house fronts"""
        import mainroads as MRk_
        return MRk_.on() and self.S is not None and self.S.get("net") is not None

    def _margin(self, Q, mg):
''')
r('''            bad = []
            for u in np.linspace(lo[0], hi[0], 11):
''', '''            bad = []
            if self.kerb_net():
                import roadnet as NETt_
                G_ = np.array([(u, v) for u in np.linspace(lo[0], hi[0], 13) for v in np.linspace(lo[1], hi[1], 9)])
                f_ = np.asarray(NETt_.field_at(self.S, np.c_[rc[0] + G_[:, 0] * ct - G_[:, 1] * st, rc[1] + G_[:, 0] * st + G_[:, 1] * ct]))
                bad = [tuple(q) for q in G_[f_ < 0.25]]
            for u in np.linspace(lo[0], hi[0], 11):
''')
r('''            hit = dmin < self.hw + mg_
            for k_ in range(len(P)):
''', '''            hit = dmin < self.hw + mg_
            if not hit and self.kerb_net():
                import roadnet as NETh_
                A_ = np.vstack([P[k_] + (P[(k_ + 1) % len(P)] - P[k_]) * np.linspace(0, 1, max(2, int(np.hypot(*(P[(k_ + 1) % len(P)] - P[k_])) / 0.7)))[:, None] for k_ in range(len(P))])
                hit = float(np.asarray(NETh_.field_at(self.S, A_)).min()) < mg_
            for k_ in range(len(P)):
''')
r('''                    if min(self.road_dist(float(rc_[0] + u_ * ra_ * ct_ - v_ * rb_ * st2_), float(rc_[1] + u_ * ra_ * st2_ + v_ * rb_ * ct_))
                           for u_ in np.linspace(-1, 1, 13) for v_ in np.linspace(-1, 1, 9)) < self.hw + 0.2:
''', '''                    over_ = False
                    if self.kerb_net():
                        import roadnet as NETr_
                        over_ = float(np.asarray(NETr_.field_at(self.S, np.array([(rc_[0] + u_ * ra_ * ct_ - v_ * rb_ * st2_, rc_[1] + u_ * ra_ * st2_ + v_ * rb_ * ct_)
                                                                                  for u_ in np.linspace(-1, 1, 13) for v_ in np.linspace(-1, 1, 9)]))).min()) < 0.25
                    if over_ or min(self.road_dist(float(rc_[0] + u_ * ra_ * ct_ - v_ * rb_ * st2_), float(rc_[1] + u_ * ra_ * st2_ + v_ * rb_ * ct_))
                           for u_ in np.linspace(-1, 1, 13) for v_ in np.linspace(-1, 1, 9)) < self.hw + 0.2:
''')
# whatever stands on the asphalt between the cells' points
r('''                if bad.any():
                    if mat in ("det_concrete", "det_lawn"):   # (a roundabout island's kerb''', '''                if self.kerb_net() and mat.startswith(("det_wood", "det_metal", "det_fence", "det_stone", "det_glass", "det_sg_", "det_signback", "det_rs", "det_delineator", "det_wall", "det_bld", "det_socle", "det_roof", "det_door")):
                    # v102: thin things slipped between the 1 m cells (posts, graves, rail ends): the network's outline itself, at the road's own height
                    import roadnet as NETq_
                    T_ = V[F]
                    q_ = np.nonzero(~bad)[0]
                    fq_ = np.asarray(NETq_.field_at(self.S, cen[q_, :2]))
                    q_ = q_[fq_ < (-0.9 if mat.startswith(("det_wall", "det_bld", "det_socle", "det_roof", "det_door")) else -0.3)]
                    if len(q_):
                        lot_ = np.zeros(len(q_), bool)
                        for lt_ in self.S.get("lots") or ():
                            in2_ = np.nonzero(((cen[q_, :2] > lt_["P"].min(0) - 1) & (cen[q_, :2] < lt_["P"].max(0) + 1)).all(1) & ~lot_)[0]
                            if len(in2_):
                                lot_[in2_[np.asarray(NETq_.poly_sdf(cen[q_[in2_], 0], cen[q_[in2_], 1], lt_["P"])) < 0.5]] = True
                        q_ = q_[~lot_]
                    if len(q_):
                        zr_ = np.asarray(NETq_.surface(self.S, cen[q_, :2])) - float(self.c.get("base", 0.0))
                        zl_ = T_[q_][:, :, 2].min(1)
                        k2_ = (zl_ < zr_ + (3.0 if mat.startswith(("det_wall", "det_bld", "det_socle", "det_roof", "det_door")) else 3.8)) & (T_[q_][:, :, 2].max(1) > zr_ - 0.5)
                        for e_ in q_[k2_]:
                            if not mat.startswith("det_metal") or not self.in_median(float(cen[e_, 0]), float(cen[e_, 1])):
                                bad[e_] = True
                if bad.any():
                    if mat in ("det_concrete", "det_lawn"):   # (a roundabout island's kerb''')
ast.parse(s); open("detail_build.py", "w", encoding="utf-8", newline="\n").write(s); print("ok detail_build")
