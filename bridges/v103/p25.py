def edit(f,pairs):
    s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
    for a,b in pairs:
        a,b=a.replace("\n",nl),b.replace("\n",nl); assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
edit("build_track.py",[('''        clean_ = [i_ for i_ in broad_i if skeys[i_] in prof_''','''        if TC.T.get("main_roads"):
            # v103: no trunk closer than 1.5 m to the asphalt of a numbered road (the photo's trees are good to about 2 m): moved out to 1.9 m, dropped
            # where another road is in the way. Streets without a number keep their kerbside trees
            try:
                import math as _m
                low_kind_ = np.array([skeys[i].startswith(("bush", "fern", "nettle", "tallgrass", "shrub")) for i in vidx])
                cand_ = np.nonzero((d_road_ < 1.5) & ~low_kind_ & (spr_h * sc_t > 3.0))[0]
                away_ = np.zeros(n_tr, bool)
                n_num_ = n_mv_ = 0
                for k in cand_:
                    p_ = np.array([px[k], py[k]], float)
                    il_, dl_ = (float(np.ravel(v_)[0]) for v_ in nearest_many(kd, p_[None]))
                    il_ = int(il_)
                    c_ = None
                    if dl_ - hw < 1.5 and (ref_at[il_] or TC.T.get("ref_all")):
                        c_ = np.array([x[il_], y[il_]], float)
                    elif S_st is not None and st_idx is not None:
                        q_, dq_ = st_idx.query(float(p_[0]), float(p_[1]), 2)
                        if q_ is not None and S_st["ways"][int(S_st["swid"][q_])].get("ref"):
                            c_ = np.array([S_st["sx"][q_], S_st["sy"][q_]], float)
                    if c_ is None:
                        continue
                    n_num_ += 1
                    u_ = (p_ - c_) / max(float(np.hypot(*(p_ - c_))), 1e-6)
                    p2_ = p_ + u_ * (1.9 - float(d_road_[k]))
                    d2_ = max(0.0, float(np.ravel(nearest_many(kd, p2_[None])[1])[0]) - hw)
                    if S_st is not None and S_st.get("net") is not None:
                        d2_ = min(d2_, max(0.0, float(np.ravel(_NET.field_at(S_st, p2_[None]))[0])))
                    if d2_ < 1.5:
                        away_[k] = True
                    else:
                        px[k], py[k], pz[k], d_road_[k] = p2_[0], p2_[1], ground_fn(float(p2_[0]), float(p2_[1])), d2_
                        n_mv_ += 1
                log("trees: %d trunks stood closer than 1.5 m to a numbered road (%d to any road): %d moved out, %d dropped" % (n_num_, len(cand_), n_mv_, int(away_.sum())))
                if away_.any():
                    g_ = ~away_
                    px, py, pz, pb, pat, vidx, rot, flip, smul_t, is_near, sc_t, squeeze_t, d_road_ = (a_[g_] for a_ in (px, py, pz, pb, pat, vidx, rot, flip, smul_t, is_near, sc_t, squeeze_t, d_road_))
                    n_forest = int(g_[:n_forest].sum())
                    n_tr = len(px)
            except Exception as e:  # noqa
                import traceback
                log("trees at the lane skipped:", e)
                traceback.print_exc()
        clean_ = [i_ for i_ in broad_i if skeys[i_] in prof_''')])
