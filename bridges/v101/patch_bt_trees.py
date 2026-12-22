s=open("build_track.py",encoding="utf-8").read()
old='''        try:
            import places as _PLt
            if _PLt.STATE:                                   # the meadow at Szent Istvan u. 59, the yard of Kele u. 15'''
new='''        if TC.NAME == "ajka":                                 # v101: the plant's yards by the Gyar utca crossing (plant_yard.py;
            import plant_yard as _PYt                         # OSM's wood 320532061 covers the bare gravel yard)
            op_ = ~_PYt.clear_mask(cx_[keep_t], cy_[keep_t])
            keep_t, pz = keep_t[op_], pz[op_]
            if extra_trees:
                ke_ = ~_PYt.clear_mask(np.array([t_[0] for t_ in extra_trees], float), np.array([t_[1] for t_ in extra_trees], float))
                extra_trees = [t_ for t_, b_ in zip(extra_trees, ke_) if b_]
            log("plant yard: %d trees / bushes off the yards" % int((~op_).sum()))
        try:
            import places as _PLt
            if _PLt.STATE:                                   # the meadow at Szent Istvan u. 59, the yard of Kele u. 15'''
assert s.count(old)==1
s=s.replace(old,new)
open("build_track.py","w",encoding="utf-8").write(s); print("ok")
