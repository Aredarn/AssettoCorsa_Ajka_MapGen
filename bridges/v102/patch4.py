import ast
def rep(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:100]); s = s.replace(a, b)
    ast.parse(s); open(f, "w", encoding="utf-8", newline="\n").write(s); print("ok", f)
rep("build_track.py", [('''                rural_ = set(TC.T.get("rural_ways") or ())
''', '''                if TC.T.get("main_roads"):
                    # v102: the ring road and every other main road signed 70 and more: no kerbs, footpaths, village lamps along them (ragged strips of
                    # pavement lay beside the 2 x 2 lanes and round the 8 / 77 junction); the slip roads go with the road they leave
                    n_mr_, fast_ = 0, []
                    for w_ in S_["ways"]:
                        if w_.get("dual") or w_.get("aux") or (w_["cls"] in ("trunk", "primary", "secondary") and (w_.get("vmax") or 0) >= 70):
                            w_["town"], w_["rural"], w_["rural_notrees"] = False, True, True
                            fast_.append(np.asarray(w_["P"], float)[[0, -1]])
                            n_mr_ += 1
                    if fast_:
                        fast_ = np.vstack(fast_)
                        for w_ in S_["ways"]:
                            if w_["cls"].endswith("_link") and min(np.hypot(*(fast_ - w_["P"][e_]).T).min() for e_ in (0, -1)) < 12.0:
                                w_["town"], w_["rural"], w_["rural_notrees"] = False, True, True
                                n_mr_ += 1
                    log("open streets: %d pieces of fast main road and their slip roads without kerbs and footpaths" % n_mr_)
                rural_ = set(TC.T.get("rural_ways") or ())
''')])
