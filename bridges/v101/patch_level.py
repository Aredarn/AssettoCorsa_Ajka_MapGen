def sub(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b, n in pairs:
        assert s.count(a) == n, (f, s.count(a), a[:70])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8").write(s)

sub("streets.py", [('''def loop_at(B, Q):
''', '''def own_level(S, P, z, zl, de, w):
    """v101: the loop's weight w at points P (street height z, loop height zl, de m from its edge) without the streets
    that pass OVER the loop on a bridge (or under its own): within S["over_loop"] = [(x, y, r)] a point of a street more
    than 2 m off the loop's height keeps the street's own (road 8 past Marko sank to 8313 at its bridge's end)"""
    D = (S or {}).get("over_loop")
    if not D:
        return w
    P = np.asarray(P, float).reshape(-1, 2)
    z, zl, de, w = (np.array(np.broadcast_to(v, len(P)), float) for v in (z, zl, de, w))
    sx, sy, sh = np.asarray(S["sx"], float), np.asarray(S["sy"], float), np.asarray(S["shw"], float)
    for cx, cy, r in D:
        k = np.nonzero((np.hypot(P[:, 0] - cx, P[:, 1] - cy) < r) & (np.abs(z - zl) > 2.0) & (w > 0))[0]
        q = np.nonzero(np.hypot(sx - cx, sy - cy) < r + 20.0)[0]
        if not len(k) or not len(q):
            continue
        for c0 in range(0, len(k), 4000):
            kk = k[c0:c0 + 4000]
            ds = (np.hypot(P[kk, 0][:, None] - sx[q][None], P[kk, 1][:, None] - sy[q][None]) - sh[q][None]).min(1)
            w[kk[ds < np.maximum(de[kk], 0.0) + 0.3]] = 0.0          # (nearer the street than the loop: the street's)
    return w


def loop_at(B, Q):
''', 1),
('''    zl, de = loop_at(B, Q)
    wb = loop_w(de)
''', '''    zl, de = loop_at(B, Q)
    wb = own_level(getattr(B, "S", None), Q, z, zl, de, loop_w(de))
''', 1),
('''        zl, de = loop_z(P_out)
        wb = loop_w(de)
''', '''        zl, de = loop_z(P_out)
        wb = own_level(S, P_out, Z, zl, de, loop_w(de))
''', 1)])
sub("roadnet.py", [('''    wl = ST.loop_w(de)
    A = A * (1 - wl)''', '''    wl = ST.own_level(S, V, A, zl, de, ST.loop_w(de))
    A = A * (1 - wl)''', 1),
('''        zl, de = loop_z(P)
        wb = ST.loop_w(de)
''', '''        zl, de = loop_z(P)
        wb = ST.own_level(S, P, Z, zl, de, ST.loop_w(de))
''', 1)])
sub("build_track.py", [('''                wb_ = _ST.loop_w(de_)
                cap_ = cap_ * (1 - wb_)''', '''                wb_ = _ST.own_level(S_st, pts[on_], cap_, zl_, de_, _ST.loop_w(de_))
                cap_ = cap_ * (1 - wb_)''', 1),
('''            wb_ = _ST.loop_w(de_)
            capb_ = capb_ * (1 - wb_)''', '''            wb_ = _ST.own_level(S_st, pts[k_b], capb_, zl_, de_, _ST.loop_w(de_))
            capb_ = capb_ * (1 - wb_)''', 1),
('''        wb_ = _ST.loop_w(de_)
        za_ = za_ * (1 - wb_)''', '''        wb_ = _ST.own_level(S_st, Qc_, za_, zl_, de_, _ST.loop_w(de_))
        za_ = za_ * (1 - wb_)''', 1),
('''                wl_ = float(_ST.loop_w(de_)[0])
''', '''                wl_ = float(_ST.own_level(S_st, q_, zs_, zl_, de_, _ST.loop_w(de_))[0])
''', 1),
('''                              for xs_ in loop_xs]                                     # (bridges_auto.loop_decks)''',
 '''                              for xs_ in loop_xs]                                     # (bridges_auto.loop_decks)
        S_rb["over_loop"] = [(*xs_["at"], 85.0) for xs_ in loop_xs]                 # (streets.own_level)''', 1)])
s = open("bridges_auto.py", encoding="utf-8").read()
a = '''    for k, d in enumerate(decks):
        if not d.get("auto") or k in done:
            continue
        if d.get("z_fixed") is not None:'''
assert s.count(a) == 1
s = s.replace(a, '''    if loop is not None:                               # v101: where a street passes over the loop (streets.own_level)
        for d in decks:
            Pk = np.asarray(d["P"], float)
            Lk = _arc(Pk)
            for sc, _, _ in under_loop(Pk, Lk, loop, hw):
                S.setdefault("over_loop", []).append((float(np.interp(sc, Lk, Pk[:, 0])), float(np.interp(sc, Lk, Pk[:, 1])),
                                                      Lk[-1] / 2 + 45.0))
''' + a)
open("bridges_auto.py", "w", encoding="utf-8").write(s)
print("ok")
