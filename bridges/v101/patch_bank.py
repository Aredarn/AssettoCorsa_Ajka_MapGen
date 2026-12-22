def sub(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:80])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8").write(s)
sub("build_track.py", [
('''            tcls[(slope > 9.0) & (tcls >= 4) & (np.hypot(cen[:, 0] - dx_, cen[:, 1] - dy_) < dr_ + 45.0)] = 0
''', '''            tcls[(slope > 9.0) & ((tcls >= 4) | (tcls == 2)) & (raw_c != landuse.BARE) &
                 (np.hypot(cen[:, 0] - dx_, cen[:, 1] - dy_) < dr_ + 45.0)] = 0
        for d_ in (S_st or {}).get("decks") or ():                   # ... and every other bridge's: no bare rock on its banks
            Pd_ = np.asarray(d_["P"], float)
            dr_ = 0.5 * float(np.hypot(*(Pd_[-1] - Pd_[0]))) + 60.0
            tcls[(tcls == 2) & (raw_c != landuse.BARE) &
                 (np.hypot(cen[:, 0] - Pd_[:, 0].mean(), cen[:, 1] - Pd_[:, 1].mean()) < dr_)] = 0
'''),
('''                cards = landuse_build.crop_cards(lu, x, y, nx, ny, tx, ty, hw, step, kd.find, ground_fn, VERGE_M)
''', '''                cards = landuse_build.crop_cards(lu, x, y, nx, ny, tx, ty, hw, step, kd.find, ground_fn, VERGE_M,
                                                 clear=(S_st or {}).get("over_loop") or ())
''')])
sub("landuse_build.py", [
('''               layers=(0.25, 0.95, 1.75, 2.7)):
''', '''               layers=(0.25, 0.95, 1.75, 2.7), clear=()):
'''),
('''        for i in idx:
            found = None
            for d in np.arange(hw + verge, hw + max_dist, 1.0):
''', '''        for i in idx:
            found = None
            if any(math.hypot(x[i] - c_[0], y[i] - c_[1]) < c_[2] for c_ in clear):   # v101: a bridge's grass banks
                hits.append(None)
                continue
            for d in np.arange(hw + verge, hw + max_dist, 1.0):
''')])
print("ok")
