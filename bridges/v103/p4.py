def edit(f,pairs):
    s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
    for a,b in pairs:
        a,b=a.replace("\n",nl),b.replace("\n",nl); assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
edit("streets.py",[('''def _aerial_fix(elements, to_local, log=print):
''','''AERIAL_WEIGHT = dict(motorway=30.0, trunk=30.0, primary=30.0, secondary=20.0, tertiary=12.0, unclassified=4.0, residential=2.0)


def _aerial_trend(geo, data, to_local, log=print):
    """v103 (the user: "random S bends in straights"): the offset measured on the aerial photo jumps about by 2-3 m along a road (tree shadows, verges, parked
    cars), and laid on the line point by point it bent straight roads. Only its slow part counts: whole roads strung together, features shorter than some
    400 m left out; where nothing was measured it fades out over hundreds of metres. -> (points, shifts, weights)"""
    import dual as DU
    import road_heights as RH
    W = {}
    for i, e in geo.items():
        t = e.get("tags") or {}
        g = [p for p in e.get("geometry") or [] if p]
        if t.get("highway") in CLASS and t.get("junction") not in ("roundabout", "circular") and len(g) >= 2:
            X, Y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
            P = np.c_[X, Y]
            if np.hypot(*np.diff(P, axis=0).T).sum() > 1.0:
                W[i] = (t, P)
    MP, MD, MW, raw, left = [], [], [], [], []
    for seq in RH._chains(W):
        Ls, off, wgt, S0, a = [], [], [], [], 0.0
        for i, r in seq:
            P = W[i][1]
            l_ = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            m = data.get(str(i))
            if m and m.get("prof"):
                R = np.array(m["prof"], float)
                if len(R) >= 3:
                    o = R[:, 2]
                    om = np.array([np.median(o[max(0, k - 2):k + 3]) for k in range(len(o))])
                    ok = (np.abs(o - om) < 1.5) & (np.abs(om) <= AERIAL_MAX)
                    s = R[ok, 0]
                    S0.append(a + (l_[-1] - s if r else s))
                    off.append(-om[ok] if r else om[ok])
            Ls.append(P[::-1] if r else P)
            a += l_[-1]
        P = np.vstack(Ls)
        P = P[np.r_[True, np.hypot(*np.diff(P, axis=0).T) > 0.05]]
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        if not S0 or not sum(len(q) for q in S0) or L[-1] < 5.0:
            continue
        s, o = np.concatenate(S0), np.concatenate(off)
        g = np.linspace(0, L[-1], max(3, int(L[-1] / 8.0) + 1))
        ds = g[1] - g[0]
        k = np.clip(np.round(s / ds).astype(int), 0, len(g) - 1)
        y, w = np.zeros(len(g)), np.full(len(g), 0.02)
        for q in np.unique(k):
            y[q], w[q] = np.median(o[k == q]), 1.0
        if L[-1] < 220.0 or len(g) < 8:
            x = np.full(len(g), float(np.median(o)) * min(1.0, len(o) / 5.0))
        else:
            x = DU._smooth(y, w, 75.0, ds=ds)
            for _ in range(4):
                x = DU._smooth(y, w / (1.0 + ((y - x) / 0.8) ** 2), 75.0, ds=ds)
        x = np.clip(x, -AERIAL_MAX, AERIAL_MAX)
        Q = np.c_[np.interp(g, L, P[:, 0]), np.interp(g, L, P[:, 1])]
        T = np.c_[np.interp(g + 6, L, P[:, 0]) - np.interp(g - 6, L, P[:, 0]), np.interp(g + 6, L, P[:, 1]) - np.interp(g - 6, L, P[:, 1])]
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        MP.append(Q)
        MD.append(np.c_[-T[:, 1], T[:, 0]] * x[:, None])
        MW.append(np.full(len(g), AERIAL_WEIGHT.get(W[seq[0][0]][0]["highway"].replace("_link", ""), 1.0)))
        raw.append(np.abs(o)); left.append(np.abs(x))
    if not MP:
        return None
    log("open streets: aerial photo offsets as whole roads: %d roads, measured median %.1f m, used median %.1f m, at most %.1f m" % (
        len(MP), float(np.median(np.concatenate(raw))), float(np.median(np.concatenate(left))), max(float(q.max()) for q in left)))
    return np.vstack(MP), np.vstack(MD), np.concatenate(MW)


def _aerial_fix(elements, to_local, log=print):
'''),
('''    if not MP:
        return None, widths
    MP, MD = np.vstack(MP), np.vstack(MD)
''','''    if not MP:
        return None, widths
    MP, MD = np.vstack(MP), np.vstack(MD)
    MW = np.ones(len(MP))
    import mainroads as MR_
    if MR_.on():
        hw_ = {e["id"]: e for e in elements if e.get("type") == "way" and (e.get("tags") or {}).get("highway")}
        r_ = _aerial_trend(hw_, data, to_local, log=log)
        if r_ is None:
            return None, widths
        MP, MD, MW = r_
'''),
('''            w = np.exp(-0.5 * r2 / AERIAL_SIGMA ** 2)
            out[j] =''','''            w = np.exp(-0.5 * r2 / AERIAL_SIGMA ** 2) * MW[ks]
            out[j] ='''),
('''                Xd_, Yd_ = to_local(np.array([p["lon"] for p in g_]), np.array([p["lat"] for p in g_]))
                deck_ways.append(dict(P=np.c_[Xd_, Yd_], id''','''                Xd_, Yd_ = to_local(np.array([p["lon"] for p in g_]), np.array([p["lat"] for p in g_]))
                import mainroads as MR_
                if displace is not None and MR_.on():          # v103: the deck moves with the road it carries (it stood beside its line)
                    Pd_ = np.c_[Xd_, Yd_]
                    fd_ = np.clip((np.asarray(near_loop(Pd_)[1], float) - hw - 6.0) / 20.0, 0.0, 1.0)
                    Pd_ = Pd_ + displace(Pd_) * (fd_ * fd_ * (3 - 2 * fd_))[:, None]
                    Xd_, Yd_ = Pd_[:, 0], Pd_[:, 1]
                deck_ways.append(dict(P=np.c_[Xd_, Yd_], id''')])
