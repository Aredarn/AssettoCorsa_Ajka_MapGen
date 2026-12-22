s = open("build_track.py", encoding="utf-8").read()
old = '''        if loop_deck.any():
            zb[zb_deck_[0]] = zb_deck_[1]                 # (v101: a loop deck span's edges: the ground under it)
'''
new = '''        if loop_deck.any():
            zb[zb_deck_[0]] = zb_deck_[1]                 # (v101: a loop deck span's edges: the ground under it)
            # ... and points added since (the street network's rows follow the loop's height: green cones up to the
            # deck, Burger King's bridge): no ground beside or under a span higher than the land there
            gi_, gd_ = nearest_many(kd, pts)
            gk_ = np.nonzero(loop_deck[gi_] & (gd_ < hw + 25.0))[0]
            if len(gk_):
                gq_, ge_ = nearest_many(kd_fl, pts[gk_])
                gw_ = 1.0 - smoothstep((ge_ - hw) / BLEND_DIST)
                gz_ = dem_at(pts[gk_, 0], pts[gk_, 1]) * (1 - gw_) + zr[fl_idx[gq_]] * gw_
                gz_ = np.minimum(gz_, zr[gi_[gk_]] - 1.15 - 0.4)
                gh_ = zp[gk_] > gz_ + 0.4
                zp[gk_[gh_]] = gz_[gh_]
                log("loop deck spans: %d later ground points beside and under them brought down too" % int(gh_.sum()))
'''
assert s.count(old) == 1
s = s.replace(old, new)
open("build_track.py", "w", encoding="utf-8").write(s)
import json
f = "cache_shared/dual_clear.json"
d = json.load(open(f, encoding="utf-8")); d[0]["dz"] = 2.6
json.dump(d, open(f, "w", encoding="utf-8"), indent=1)
print("ok")
