def sub(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:80])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8").write(s)
sub("railway.py", [('''def near_rail_mask(rail, px, py, dist=5.0):
''', '''def clear_bed(rail, pts, zp, free=None, log=print):
    """v101: no ground over the bed: the formation's points come every 6 m, 2.4 m either side, and a point of the land
    between them stayed at the height of the cutting's top - a green pyramid across the rails (Varoslod, under road 8).
    free(points) -> True where a street has its own ground. Returns zp"""
    zp = np.asarray(zp, float).copy()
    n_, mx = 0, 0.0
    for t in rail["tracks"]:
        if t.get("rail_bridge") and t.get("over"):
            continue
        P, z = np.asarray(t["P"], float), np.asarray(t["z"], float)
        if len(P) < 2:
            continue
        c = np.nonzero(((pts > P.min(0) - 5) & (pts < P.max(0) + 5)).all(1))[0]
        a, v = P[:-1], P[1:] - P[:-1]
        vv = np.maximum((v ** 2).sum(1), 1e-9)
        for q0 in range(0, len(c), 2000):
            k = c[q0:q0 + 2000]
            w = pts[k][:, None] - a[None]
            u = np.clip((w * v[None]).sum(2) / vv[None], 0.0, 1.0)
            d = np.hypot(w[..., 0] - u * v[None, :, 0], w[..., 1] - u * v[None, :, 1])
            j = d.argmin(1)
            r = np.arange(len(k))
            dm, zt = d[r, j], z[j] + u[r, j] * (z[j + 1] - z[j])
            top = zt - np.where(dm < 3.0, 0.45, 0.75)
            hi = (dm < 4.25) & (zp[k] > top + 0.05)
            if hi.any() and free is not None:
                hi[hi] = ~np.asarray(free(pts[k[hi]]), bool)
            if hi.any():
                n_ += int(hi.sum())
                mx = max(mx, float((zp[k] - top)[hi].max()))
                zp[k[hi]] = top[hi]
    log("railway: %d ground points on the bed brought down to it (up to %.1f m)" % (n_, mx))
    return zp


def near_rail_mask(rail, px, py, dist=5.0):
''')])
sub("build_track.py", [('''        pts, zp = _BA.clamp_terrain(S_st, pts, zp, log=log)
''', '''        pts, zp = _BA.clamp_terrain(S_st, pts, zp, log=log)
    if det_prep is not None and (det_prep.get("railway") or {}).get("tracks"):
        try:
            import railway as _RW

            def rail_free_(P_):                                      # (level crossings keep the street's ground, the loop its own)
                f_ = nearest_many(kd, P_)[1] < hw + 3.0
                if S_st is not None and S_st.get("net") is not None:
                    import roadnet as _NR2
                    f_ = f_ | (_NR2.field_at(S_st, P_) < 2.8)
                return f_
            zp = _RW.clear_bed(det_prep["railway"], pts, zp, rail_free_, log=log)
        except Exception as e:  # noqa
            import traceback
            log("railway bed skipped:", e)
            traceback.print_exc()
''')])
print("ok")
