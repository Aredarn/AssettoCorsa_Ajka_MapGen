s = open("build_track.py", encoding="utf-8").read()
old = '''    kd_nd = None
    if loop_deck.any():'''
new = '''    kd_nd = kd_fl = None
    if loop_deck.any():
        # ... and without the lifted road either side of it: the ground under and beside a deck is the land's own
        lift_ = np.zeros(N)
        for xs_ in loop_xs:
            lift_ = lift_ + xs_["dz"]
        fl_idx = np.nonzero((lift_ < 0.3) & ~loop_deck)[0]
        kd_fl = kdtree.KDTree(len(fl_idx))
        for k_, i_ in enumerate(fl_idx):
            kd_fl.insert((x[i_], y[i_], 0.0), k_)
        kd_fl.balance()'''
assert s.count(old) == 1
s = s.replace(old, new)
old = '''        und_ = loop_deck[pi_all_]
        zp[und_] = np.minimum(zp[und_], zr[pi_all_[und_]] - 1.15 - 0.4)
        bi_ = np.r_[np.nonzero(loop_deck)[0], N + np.nonzero(loop_deck)[0]]
        bq_, bd_ = nearest_many(kd_nd, bnd[bi_])
        bq_ = nd_idx[bq_]
'''
new = '''        und_ = np.nonzero(loop_deck[pi_all_])[0]
        uq_, ud_ = nearest_many(kd_fl, pts[und_])
        uq_ = fl_idx[uq_]
        wu_ = 1.0 - smoothstep((ud_ - hw) / BLEND_DIST)
        zu_ = z_dem[und_] * (1 - wu_) + zr[uq_] * wu_ + extra_dz[und_]
        zp[und_] = np.minimum(zu_, zr[pi_all_[und_]] - 1.15 - 0.4)
        bi_ = np.r_[np.nonzero(loop_deck)[0], N + np.nonzero(loop_deck)[0]]
        bq_, bd_ = nearest_many(kd_fl, bnd[bi_])
        bq_ = fl_idx[bq_]
'''
assert s.count(old) == 1
s = s.replace(old, new)
old = '''        log("loop deck spans: %d road-edge points and %d ground points under them brought down to the ground below" % (
            len(bi_), int(und_.sum())))'''
new = '''        log("loop deck spans: %d road-edge points and %d ground points under them brought down to the ground below" % (
            len(bi_), len(und_)))'''
assert s.count(old) == 1
s = s.replace(old, new)
open("build_track.py", "w", encoding="utf-8").write(s)
print("ok")
