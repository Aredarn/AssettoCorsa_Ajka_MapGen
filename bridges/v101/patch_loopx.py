# v101 point 10: the loop crossing itself on a bridge (Veszprem, Burger King's cloverleaf)
s = open("build_track.py", encoding="utf-8").read()

# 1. the helper, before limit_grade
old = '''def limit_grade(z, ds, gmax, step, sigma_m=18.0, iters=600):'''
new = '''def loop_self_bridges(x, y, zr, s_arc, length, hw, loop_osm, to_m, ox, oy, log=print):
    """v101: where the loop crosses itself and one pass is an OSM bridge (Veszprem: under the 82 bridge by Burger King at
    km 10.66, over it at km 10.92 after the cloverleaf ramp). The bridge pass is lifted clear of the other (a smooth
    hump along it, the other pass keeps its height); its samples over the other road are a deck span (no ground of
    its own under it; bridges_auto.loop_decks draws the beams, rails, soffit and abutments).
    -> [dict(span=sample indices, dz=(N,) lift, need, s_up, s_low, at=(x, y))]"""
    import bridges_auto as BA_
    N = len(x)
    L = np.c_[x, y]
    Lc = np.vstack([L, L[:1]])
    sc = np.r_[s_arc, length]
    xs = BA_._segx(Lc, Lc)
    br = []
    for e_ in (loop_osm or {}).get("elements", []):
        t_ = e_.get("tags", {})
        g_ = [q_ for q_ in (e_.get("geometry") or []) if q_]
        if e_.get("type") == "way" and t_.get("highway") and t_.get("bridge") not in (None, "no") and len(g_) >= 2:
            gx_, gy_ = to_m.transform([q_["lon"] for q_ in g_], [q_["lat"] for q_ in g_])
            br.append(np.c_[np.asarray(gx_) - ox, np.asarray(gy_) - oy])

    def bdist(p):
        d = 1e9
        for B in br:
            if (np.abs(B - p).min(0) > 60).any():
                continue
            a, b = B[:-1], B[1:]
            ab = b - a
            t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
            d = min(d, float(np.hypot(*(a + ab * t[:, None] - p).T).min()))
        return d

    def cdist(a, b):
        d = abs(a - b) % length
        return min(d, length - d)
    out, seen = [], []
    for i, t, j, u in xs:
        sa, sb = sc[i] + t * (sc[i + 1] - sc[i]), sc[j] + u * (sc[j + 1] - sc[j])
        if cdist(sa, sb) < 60.0 or any(cdist(sa, q0) < 30.0 and cdist(sb, q1) < 30.0 for q0, q1 in seen):
            continue
        seen += [(sa, sb), (sb, sa)]
        p = L[i % N] + t * (L[(i + 1) % N] - L[i % N])
        # which pass is the bridge: OSM bridge=yes along it within +-12 m of the crossing
        dA = min(bdist(np.array([np.interp(q, s_arc, x), np.interp(q, s_arc, y)])) for q in ((sa - 8) % length, (sa + 8) % length))
        dB = min(bdist(np.array([np.interp(q, s_arc, x), np.interp(q, s_arc, y)])) for q in ((sb - 8) % length, (sb + 8) % length))
        if min(dA, dB) > 4.0:
            log("loop crosses itself at (%.0f, %.0f), km %.3f / %.3f: no OSM bridge on either pass, left as it is" % (
                p[0], p[1], sa / 1000, sb / 1000))
            continue
        s_up, s_low = (sa, sb) if dA < dB else (sb, sa)
        z_up, z_low = float(np.interp(s_up, s_arc, zr)), float(np.interp(s_low, s_arc, zr))
        need = z_low + BA_.CLEAR_ROAD + BA_.THICK + 0.1 - z_up
        gap = cdist(s_up, s_low)
        R = min(max(80.0, 1.6 * max(need, 0.0) / 0.045), gap - 40.0)
        dd = np.minimum(np.abs(s_arc - s_up), length - np.abs(s_arc - s_up))
        tt = np.clip(1.0 - dd / max(R, 1.0), 0.0, 1.0)
        dz = max(need, 0.0) * tt * tt * (3 - 2 * tt)
        ia, ib = (i, j) if dA < dB else (j, i)
        v1, v2 = L[(ia + 1) % N] - L[ia % N], L[(ib + 1) % N] - L[ib % N]
        sn = abs(v1[0] * v2[1] - v1[1] * v2[0]) / max(np.hypot(*v1) * np.hypot(*v2), 1e-9)
        half = (hw + BA_.EDGE + 2.0) / max(sn, 0.3) + 1.0
        span = np.nonzero(dd <= half)[0]
        out.append(dict(span=span, dz=dz, need=need, s_up=s_up, s_low=s_low, at=(float(p[0]), float(p[1]))))
        log("loop crosses itself at (%.0f, %.0f): km %.3f over km %.3f on a bridge - lifted %.1f m (over +-%.0f m) to "
            "%.1f m over the road under it, a %.0f m deck span" % (p[0], p[1], s_up / 1000, s_low / 1000, max(need, 0.0), R,
                                                                 BA_.CLEAR_ROAD + BA_.THICK + 0.1, 2 * half))
        if 1.5 * max(need, 0.0) / max(R, 1.0) > 0.08:
            log("  WARNING: the ramp to it is steep (%.0f %%)" % (150 * need / R))
    return out


def limit_grade(z, ds, gmax, step, sigma_m=18.0, iters=600):'''
assert s.count(old) == 1
s = s.replace(old, new)

# 2. after the grade limit: lift the bridge passes
old = '''    log("road elevation %.0f - %.0f m, max grade %.1f %%, median %.1f %%, total climb ~%.0f m" %
        (zr.min(), zr.max(), grade.max() * 100, 100 * np.median(grade), np.clip(np.diff(np.r_[zr, zr[0]]), 0, None).sum()))
'''
new = '''    log("road elevation %.0f - %.0f m, max grade %.1f %%, median %.1f %%, total climb ~%.0f m" %
        (zr.min(), zr.max(), grade.max() * 100, 100 * np.median(grade), np.clip(np.diff(np.r_[zr, zr[0]]), 0, None).sum()))
    # v101: the loop over itself on a bridge (Burger King's cloverleaf in Veszprem): lifted clear, a deck span
    loop_xs, loop_deck = [], np.zeros(N, bool)
    try:
        loop_xs = loop_self_bridges(x, y, zr, s_arc, length, hw, load_json(os.path.join(CACHE_DIR, "loop_osm.json")),
                                    to_m, ox, oy, log=log)
        for xs_ in loop_xs:
            zr = zr + xs_["dz"]
            loop_deck[xs_["span"]] = True
    except Exception as e:  # noqa
        import traceback
        log("loop crossings skipped:", e)
        traceback.print_exc()
    kd_nd = None
    if loop_deck.any():
        # the centre line without the deck spans: the ground under a deck follows the road below it
        nd_idx = np.nonzero(~loop_deck)[0]
        kd_nd = kdtree.KDTree(len(nd_idx))
        for k_, i_ in enumerate(nd_idx):
            kd_nd.insert((x[i_], y[i_], 0.0), k_)
        kd_nd.balance()

    def near_ground_(P_, pi_, pd_):
        """nearest loop sample of points P_ for the ground: not a deck span sample"""
        if kd_nd is None:
            return pi_, pd_
        m_ = loop_deck[pi_]
        if m_.any():
            q_, d_ = nearest_many(kd_nd, np.asarray(P_, float)[m_])
            pi_, pd_ = pi_.copy(), pd_.copy()
            pi_[m_], pd_[m_] = nd_idx[q_], d_
        return pi_, pd_
'''
assert s.count(old) == 1
s = s.replace(old, new)

# 3. no ditch along a deck span
old = '''        ditch, dstats = detail_build.ditch_plan(dctx, det_prep["elements"])'''
new = '''        ditch, dstats = detail_build.ditch_plan(dctx, det_prep["elements"])
        if ditch is not None and loop_deck.any():
            ditch[loop_deck] = False                             # (v101: none along a bridge span of the loop)'''
assert s.count(old) == 1
s = s.replace(old, new)

# 4. terrain points: the ground under a deck span from the road below; the road edges of a span at that ground
old = '''    pi, pd = nearest_many(kd, pts)
    z_dem = dem_at(pts[:, 0], pts[:, 1])
    w = 1.0 - smoothstep((pd - hw) / BLEND_DIST)
    zp = z_dem * (1 - w) + zr[pi] * w + extra_dz
'''
new = '''    pi, pd = nearest_many(kd, pts)
    pi_all_ = pi
    pi, pd = near_ground_(pts, pi, pd)
    z_dem = dem_at(pts[:, 0], pts[:, 1])
    w = 1.0 - smoothstep((pd - hw) / BLEND_DIST)
    zp = z_dem * (1 - w) + zr[pi] * w + extra_dz
    if loop_deck.any():
        # v101: under a loop deck span the ground is the road's below; never up into the deck
        und_ = loop_deck[pi_all_]
        zp[und_] = np.minimum(zp[und_], zr[pi_all_[und_]] - 1.15 - 0.4)
        bi_ = np.r_[np.nonzero(loop_deck)[0], N + np.nonzero(loop_deck)[0]]
        bq_, bd_ = near_ground_(bnd[bi_], np.r_[np.nonzero(loop_deck)[0], np.nonzero(loop_deck)[0]], np.zeros(len(bi_)))
        bq_, bd_ = nearest_many(kd_nd, bnd[bi_])
        bq_ = nd_idx[bq_]
        wb_ = 1.0 - smoothstep((bd_ - hw) / BLEND_DIST)
        zb_new_ = dem_at(bnd[bi_, 0], bnd[bi_, 1]) * (1 - wb_) + zr[bq_] * wb_
        zb[bi_] = np.minimum(zb_new_, zr[bi_ % N] - 1.15 - 0.4)
        log("loop deck spans: %d road-edge points and %d ground points under them brought down to the ground below" % (
            len(bi_), int(und_.sum())))
'''
assert s.count(old) == 1
s = s.replace(old, new)

# 5. ground triangles: under a deck span they are not "on the loop road"
old = '''    P = ov[tri]                       # (K,3,2)
    cen = P.mean(axis=1)
    ci_all, cd = nearest_many(kd, cen)
'''
new = '''    P = ov[tri]                       # (K,3,2)
    cen = P.mean(axis=1)
    ci_all, cd = nearest_many(kd, cen)
    ci_all, cd = near_ground_(cen, ci_all, cd)          # (v101: the ground under a loop deck span is kept)
'''
assert s.count(old) == 1
s = s.replace(old, new)

# 6. the deck spans for the detail pass
old = '''    S_rb = det_prep.get("streets") if det_prep is not None else None
    if S_rb and S_rb.get("ways") and TC.T.get("open_streets"):
        try:
            import roundabouts as _RB'''
new = '''    S_rb = det_prep.get("streets") if det_prep is not None else None
    if S_rb is not None and loop_xs:
        S_rb["loop_decks"] = [dict(span=xs_["span"], at=xs_["at"]) for xs_ in loop_xs]    # (bridges_auto.loop_decks)
    if S_rb and S_rb.get("ways") and TC.T.get("open_streets"):
        try:
            import roundabouts as _RB'''
assert s.count(old) == 1
s = s.replace(old, new)
open("build_track.py", "w", encoding="utf-8").write(s)
print("ok")
