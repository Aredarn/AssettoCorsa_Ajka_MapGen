def edit(f,pairs):
    s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
    for a,b in pairs:
        a,b=a.replace("\n",nl),b.replace("\n",nl); assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
edit("build_track.py",[('''    z_raw = dem_at(x, y)
    zr = gauss_closed(z_raw, SMOOTH_Z / step)
''','''    z_raw = dem_at(x, y)
    try:                                              # v103: banks and cuttings the 25 m ground model has not (road_heights.py)
        import road_heights as _RH
        if _RH.on():
            dzr_, okr_ = _RH.dz_line(np.c_[x, y])
            z_raw = z_raw + dzr_
            log("road profile: photo heights known on %.1f km of the loop, moved by up to %.1f m, %.1f km by more than 0.5 m" % (
                okr_.sum() * step / 1000, float(np.abs(dzr_).max()), (np.abs(dzr_) > 0.5).sum() * step / 1000))
    except Exception as e:  # noqa
        log("road heights skipped:", e)
    zr = gauss_closed(z_raw, SMOOTH_Z / step)
''')])
edit("mainroads.py",[('''        d = np.asarray(zfun(G), float)
        br = np.interp(''','''        d = np.asarray(zfun(G), float)
        known = np.zeros(len(g), bool)
        if RH.on():                                           # v103: the real road over the 25 m ground model (photo heights)
            sg = np.interp(s, g, np.arange(len(g)))
            dz, a = np.zeros(len(g)), 0
            for n, _ in seq:
                b = a + len(ways[n]["P"])
                i0, i1 = max(int(sg[a]) - 1, 0), min(int(sg[b - 1]) + 2, len(g))
                v, k_ = RH.dz_way(ways[n].get("id"), G[i0:i1])
                m_ = k_ > 0
                dz[i0:i1][m_], known[i0:i1][m_] = v[m_], True
                a = b
            d = d + dz
            if np.abs(dz).max() > 0.5:
                n_dz += float((np.abs(dz) > 0.5).sum() * 3.0)
        br = np.interp('''),
('''    import streets as ST
    if not on():
        return mask, z
    ST.tables(S)''','''    import road_heights as RH
    import streets as ST
    if not on():
        return mask, z
    ST.tables(S)
    n_dz = 0.0'''),
('''    log("main roads: %d height lines over whole roads, %d samples; %d dips of the ground model bridged" % (len(CH), n_s, len(rep)))
''','''    log("main roads: %d height lines over whole roads, %d samples; %d dips of the ground model bridged; %.1f km moved by photo heights" % (
        len(CH), n_s, len(rep), n_dz / 1000))
''')])
