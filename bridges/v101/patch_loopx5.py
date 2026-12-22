import re
s = open("build_track.py", encoding="utf-8").read()
a = s.index("def loop_self_bridges(")
b = s.index("def limit_grade(")
new = '''def loop_self_bridges(x, y, zr, s_arc, length, hw, kd, loop_osm, to_m, ox, oy, log=print):
    """v101: where the loop crosses itself and one pass is an OSM bridge (Veszprem: under the 82 bridge by Burger King at
    km 10.66, over it at km 10.92 after the cloverleaf ramp). The bridge pass is lifted clear of the other (a smooth
    hump along it, the other pass keeps its height); its samples on the OSM bridge are a deck span (no ground of its
    own under it; bridges_auto.loop_decks draws the beams, rails, soffit, piers and abutments).
    -> [dict(span=sample indices, dz=(N,) lift, need, s_up, s_low, low=sample indices of the pass under it, at=(x, y))]"""
    import bridges_auto as BA_
    N = len(x)
    L = np.c_[x, y]
    br = []
    for e_ in (loop_osm or {}).get("elements", []):
        t_ = e_.get("tags", {})
        g_ = [q_ for q_ in (e_.get("geometry") or []) if q_]
        if e_.get("type") == "way" and t_.get("highway") and t_.get("bridge") not in (None, "no") and len(g_) >= 2:
            gx_, gy_ = to_m.transform([q_["lon"] for q_ in g_], [q_["lat"] for q_ in g_])
            br.append(np.c_[np.asarray(gx_) - ox, np.asarray(gy_) - oy])

    def bdist(P):
        P = np.atleast_2d(np.asarray(P, float))
        d = np.full(len(P), 1e9)
        for B in br:
            a, ab = B[:-1], np.diff(B, axis=0)
            for k in range(len(P)):
                if (np.abs(B - P[k]).min(0) > 80).any():
                    continue
                t = np.clip(((P[k] - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
                d[k] = min(d[k], float(np.hypot(*(a + ab * t[:, None] - P[k]).T).min()))
        return d

    def cdist(a, b):
        d = abs(a - b) % length
        return min(d, length - d)

    def at_s(q):
        q = np.asarray(q, float) % length
        return np.c_[np.interp(q, s_arc, x, period=length), np.interp(q, s_arc, y, period=length)]
    # candidates: samples with another part of the loop (60+ m of road away) within reach
    xs = []
    for i in range(N):
        for _, j, d in kd.find_range((x[i], y[i], 0.0), 6.0):
            if j > i and cdist(s_arc[i], s_arc[j]) > 60.0:
                ii = np.arange(i - 4, i + 5) % N
                jj = np.arange(j - 4, j + 5) % N
                for a_, t_, b_, u_ in BA_._segx(L[ii], L[jj]):
                    sa = s_arc[ii[a_]] + t_ * cdist(s_arc[ii[a_]], s_arc[ii[a_ + 1]])
                    sb = s_arc[jj[b_]] + u_ * cdist(s_arc[jj[b_]], s_arc[jj[b_ + 1]])
                    if not any(cdist(sa, q0) < 30.0 and cdist(sb, q1) < 30.0 for q0, q1, *_ in xs):
                        xs.append((sa % length, sb % length, ii[a_], jj[b_]))
    out = []
    for sa, sb, ia, ib in xs:
        p = at_s([sa])[0]
        dA = bdist(at_s([sa - 8, sa + 8])).min()
        dB = bdist(at_s([sb - 8, sb + 8])).min()
        if min(dA, dB) > 4.0:
            log("loop crosses itself at (%.0f, %.0f), km %.3f / %.3f: no OSM bridge on either pass, left as it is" % (
                p[0], p[1], sa / 1000, sb / 1000))
            continue
        (s_up, i_up), (s_low, i_low) = ((sa, ia), (sb, ib)) if dA < dB else ((sb, ib), (sa, ia))
        z_up, z_low = float(np.interp(s_up, s_arc, zr)), float(np.interp(s_low, s_arc, zr))
        need = z_low + BA_.CLEAR_ROAD + BA_.THICK + 0.1 - z_up
        gap = cdist(s_up, s_low)
        R = min(max(80.0, 1.6 * max(need, 0.0) / 0.045), gap - 40.0)
        dd = np.abs(s_arc - s_up)
        dd = np.minimum(dd, length - dd)
        tt = np.clip(1.0 - dd / max(R, 1.0), 0.0, 1.0)
        dz = max(need, 0.0) * tt * tt * (3 - 2 * tt)
        v1, v2 = L[(i_up + 1) % N] - L[i_up], L[(i_low + 1) % N] - L[i_low]
        sn = abs(v1[0] * v2[1] - v1[1] * v2[0]) / max(np.hypot(*v1) * np.hypot(*v2), 1e-9)
        half = (hw + BA_.EDGE + 2.5) / max(sn, 0.3) + 1.0
        # the deck: as long as the OSM bridge along the loop (up to +-45 m), at least over the road under it
        near_ = np.nonzero(dd <= 45.0)[0]
        onb_ = near_[bdist(L[near_]) < 4.0]
        lo_, hi_ = -half, half
        if len(onb_):
            sg_ = np.array([((s_arc[k] - s_up + length / 2) % length) - length / 2 for k in onb_])
            lo_, hi_ = min(lo_, float(sg_.min())), max(hi_, float(sg_.max()))
        sg_all = ((s_arc - s_up + length / 2) % length) - length / 2
        span = np.nonzero((sg_all >= lo_) & (sg_all <= hi_))[0]
        dl = np.abs(s_arc - s_low)
        low = np.nonzero(np.minimum(dl, length - dl) <= 50.0)[0]
        out.append(dict(span=span, dz=dz, need=need, s_up=s_up, s_low=s_low, low=low, at=(float(p[0]), float(p[1]))))
        log("loop crosses itself at (%.0f, %.0f): km %.3f over km %.3f on a bridge - lifted %.1f m (over +-%.0f m) to "
            "%.2f m over the road under it, a %.0f m deck" % (p[0], p[1], s_up / 1000, s_low / 1000, max(need, 0.0), R,
                                                             BA_.CLEAR_ROAD + BA_.THICK + 0.1, hi_ - lo_))
        if 1.5 * max(need, 0.0) / max(R, 1.0) > 0.08:
            log("  WARNING: the ramp to it is steep (%.0f %%)" % (150 * need / R))
    return out


'''
s = s[:a] + new + s[b:]
old = '''        loop_xs = loop_self_bridges(x, y, zr, s_arc, length, hw, load_json(os.path.join(CACHE_DIR, "loop_osm.json")),
                                    to_m, ox, oy, log=log)'''
new2 = '''        loop_xs = loop_self_bridges(x, y, zr, s_arc, length, hw, kd, load_json(os.path.join(CACHE_DIR, "loop_osm.json")),
                                    to_m, ox, oy, log=log)'''
assert s.count(old) == 1
s = s.replace(old, new2)
old = '''        S_rb["loop_decks"] = [dict(span=xs_["span"], at=xs_["at"], edge=SHOULDER_W if SHOULDER and TC.T.get("shoulder", True) else 0.0)
                              for xs_ in loop_xs]                                     # (bridges_auto.loop_decks)'''
new3 = '''        S_rb["loop_decks"] = [dict(span=xs_["span"], low=xs_["low"], at=xs_["at"],
                                   edge=SHOULDER_W if SHOULDER and TC.T.get("shoulder", True) else 0.0)
                              for xs_ in loop_xs]                                     # (bridges_auto.loop_decks)'''
assert s.count(old) == 1
s = s.replace(old, new3)
open("build_track.py", "w", encoding="utf-8").write(s)

s = open("bridges_auto.py", encoding="utf-8").read()
a = s.index("def loop_decks(")
b = s.index("def build(B, S, rail=None):")
new = '''def loop_decks(B, S, log=print):
    """v101: the loop's own bridge spans (it crosses itself on a bridge, build_track.loop_self_bridges): the road is the
    loop's own ribbon; here the kerbs, edge beams, guardrails (collide), railings, the soffit, piers clear of the road
    under it, and the abutments"""
    g = B.g
    n = 0
    hwa = np.asarray(B.hwv if B.hwv is not None else np.full(B.N, B.hw), float)
    for d in S.get("loop_decks") or ():
        idx = np.asarray(d["span"], int)
        if len(idx) < 2:
            continue
        C = np.c_[np.asarray(B.cx)[idx], np.asarray(B.cy)[idx]]
        zs = np.asarray(B.cz, float)[idx]
        hw = hwa[idx] + float(d.get("edge", 0.0)) + 0.05
        T = np.c_[np.asarray(B.tx)[idx], np.asarray(B.ty)[idx]]
        N = np.c_[np.asarray(B.nx)[idx], np.asarray(B.ny)[idx]]
        s = _arc(C)
        lw = np.asarray(d.get("low", ()), int)
        LP = np.c_[np.asarray(B.cx)[lw], np.asarray(B.cy)[lw]] if len(lw) else np.zeros((0, 2))
        LH = hwa[lw] + float(d.get("edge", 0.0)) + 1.0 if len(lw) else np.zeros(0)

        def free_of_low(p):
            return float((np.hypot(*(LP - p).T) - LH).min()) if len(LP) else 99.0
        for sg in (1.0, -1.0):
            def at(o):
                return C + N * (sg * (hw + o))[:, None]
            e1 = at(EDGE)
            _strip(g, "det_concrete", at(0.0), at(0.02), zs - 0.05, zs + 0.12, s)                  # kerb
            _strip(g, "det_concrete", at(0.02), e1, zs + 0.12, zs + 0.12, s, "phys", up=True)  # edge beam top
            _strip(g, "det_concrete", e1, e1, zs + 0.12, zs - 0.48, s)                        # its face
            _strip(g, "det_concrete", e1, at(-0.15), zs - 0.48, zs - 0.48, s)                 # soffit of the overhang
            _strip(g, "det_concrete", at(-0.15), at(-0.15), zs - 0.48, zs - THICK, s)         # outer girder
            _rail_w(g, at(0.32), N * sg, zs + 0.1)
            rp = at(EDGE - 0.12)                                                              # railing
            for h in (1.12, 0.75, 0.42):
                g.tube("det_metal", np.c_[rp, zs + 0.1 + h], 0.028, sides=4)
            for q in range(len(s)):
                g.box("det_metal", (rp[q][0], rp[q][1], zs[q] + 0.1), (0.05, 0.05, 1.12), uv_full=True)
        _strip(g, "det_concrete", C + N * (hw - 0.15)[:, None], C - N * (hw - 0.15)[:, None], zs - THICK, zs - THICK, s)
        for k, sg in ((0, -1.0), (-1, 1.0)):                    # abutments: across under each end, wing walls back
            t, nn = T[k], N[k]
            W = 2 * (hw[k] + EDGE)
            pr = [C[k] + nn * (W / 2) * a - t * sg * 1.2 for a in (-1, -0.5, 0, 0.5, 1)]
            zg = min(B.ground(float(p[0]), float(p[1])) for p in pr) - 1.0
            yaw = math.atan2(t[1], t[0])
            top = zs[k] - THICK + 0.02
            c = C[k] - t * sg * 0.2
            if top > zg + 0.2:
                g.box("det_concrete", (c[0], c[1], zg), (0.9, W, top - zg), yaw=yaw, tile=3.0, group="phys")
            for a in (-1, 1):
                q = C[k] + nn * a * (hw[k] + EDGE - 0.15) + t * sg * 2.6
                zq = min(B.ground(float(p[0]), float(p[1])) for p in (q + nn * a, C[k] + nn * a * (W / 2 + 0.6))) - 1.2
                zq = min(zq, zs[k] - 2.0)
                g.box("det_concrete", (q[0], q[1], zq), (5.6, 0.35, zs[k] + 0.1 - zq), yaw=yaw, tile=3.0, group="phys")
        # piers: every ~22 m, moved up to 40 % of a span so none stands on the road under it
        Ld = s[-1]
        nsp = max(1, int(math.ceil(Ld / 22.0)))
        n_p = 0
        for q in range(1, nsp):
            s0, sp = Ld * q / nsp, Ld / nsp
            best = None
            for ds in np.arange(-0.4, 0.41, 0.05) * sp:
                k = int(np.argmin(np.abs(s - s0 - ds)))
                c = C[k]
                free = min(free_of_low(c + N[k] * o) for o in (-hw[k] * 0.7, 0, hw[k] * 0.7))
                zu = zs[k] - THICK - B.ground(float(c[0]), float(c[1]))
                sc = min(free, 3.0) - abs(ds) / sp
                if free > 0.8 and zu > 2.0 and (best is None or sc > best[0]):
                    best = (sc, c, k)
            if best is None:
                continue
            _, c, k = best
            top = zs[k] - THICK
            yaw = math.atan2(T[k][1], T[k][0])
            g.box("det_concrete", (c[0], c[1], top - 0.75), (1.1, 2 * hw[k] - 0.5, 0.77), yaw=yaw, tile=3.0, group="phys",
                  bottom=True)
            for o in ((-0.6, 0.6) if hw[k] < 5.2 else (-0.68, 0.0, 0.68)):
                p = c + N[k] * hw[k] * o
                zg = B.ground(float(p[0]), float(p[1])) - 0.8
                g.box("det_concrete", (p[0], p[1], zg), (0.8, 0.8, top - 0.7 - zg), yaw=yaw, tile=3.0, group="phys")
            n_p += 1
        n += 1
        zl = float(np.asarray(B.cz, float)[lw].min()) if len(lw) else float("nan")
        log("loop deck at (%.0f, %.0f): %.0f m, deck %.1f - %.1f m, %d piers; the road under it %.1f m at the lowest" % (
            d["at"][0], d["at"][1], s[-1], zs.min(), zs.max(), n_p, zl))
    B.notes["loop_decks"] = n
    return n


'''
s = s[:a] + new + s[b:]
open("bridges_auto.py", "w", encoding="utf-8").write(s)
print("ok")
