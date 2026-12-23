def edit(f,pairs):
    s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
    for a,b in pairs:
        a,b=a.replace("\n",nl),b.replace("\n",nl); assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
edit("streets.py",[('''                                     ref=str(t.get("ref", "")), ovt=str(t.get("overtaking", "")),
''','''                                     ref=str(t.get("ref", "")), ovt=str(t.get("overtaking", "")),
                                     paint=str(t.get("lane_markings", "")), smooth=str(t.get("smoothness", "")), lanes_t=_int(t.get("lanes")),      # v103: paint_plan.py
'''),
('''    if S.get("net") is not None:
        import roadnet as NETp
        import junctions as JN_
        line_own, _ = JN_.lines(S)
''','''    if S.get("net") is not None:
        import roadnet as NETp
        import junctions as JN_
        line_own, _ = JN_.lines(S)
    import paint_plan as PPL_
    km_ = [0.0, 0.0, 0.0]
'''),
('''        if not (ring or w["cls"] in MARKED or wide or tg_):
            continue
''','''        if not (ring or w["cls"] in MARKED or wide or tg_):
            continue
        lvl_ = PPL_.level(w) if PPL_.on() and not tg_ else 2   # v103: no lines where there are none in reality (paint_plan.py)
        km_[lvl_] += Lw / 1000.0
        if lvl_ == 0:
            continue
'''),
('''        lines = [] if wide and not lane and not tg_ and w["cls"] not in MARKED else''','''        lines = [] if lvl_ == 1 or (wide and not lane and not tg_ and w["cls"] not in MARKED) else'''),
('''                if w["cls"] in MARKED and not tg_ and not w.get("town")''','''                if w["cls"] in MARKED and lvl_ == 2 and not tg_ and not w.get("town")'''),
('''    B.notes["street_marking_m"] = int(n_m)
''','''    B.notes["street_marking_m"] = int(n_m)
    if PPL_.on():
        print("[track] painted lines: %.0f km of streets with none, %.0f km a centre line only, %.0f km all lines" % tuple(km_))
''')])
edit("wear.py",[('''    if w.get("touge"):
        return w["w"] < 4.7                     # the narrow forestry road; the Csinger roads stay even
    return w["cls"] in BACK
''','''    if w.get("touge"):
        return w["w"] < 4.7                     # the narrow forestry road; the Csinger roads stay even
    import paint_plan as PP                     # v103: the unpainted numbered roads too, and what OSM calls rough; new asphalt stays new
    if PP.on() and w["cls"] not in ("service", "living_street"):
        return PP.worn(w)
    return w["cls"] in BACK
'''),
('''        gap = 55.0 if w["cls"] == "service" else 120.0 if w.get("touge") else 75.0
''','''        gap = 55.0 if w["cls"] == "service" else 120.0 if w.get("touge") else 75.0
        if w["cls"] not in BACK:
            gap = 220.0                         # (v103: a numbered back road: few potholes)
''')])
edit("build_track.py",[('''    if TC.T.get("plain_refs"):
        plain = np.array([r_ in TC.T["plain_refs"] for r_ in ref_at])
        if det_prep is not None''','''    lvl_ = None
    try:                                              # v103: paint_plan.py: 0 no lines, 1 the centre line, 2 all
        import paint_plan as _PP
        if _PP.on():
            lvl_ = _PP.level_line(np.c_[x, y], ref_at)
            kk_ = int(60.0 / step)
            sh_ = [np.convolve(np.r_[(lvl_ == v_)[-kk_:], lvl_ == v_, (lvl_ == v_)[:kk_]].astype(float), np.ones(2 * kk_ + 1), mode="same")[kk_:-kk_] for v_ in (0, 1, 2)]
            lvl_ = np.argmax(sh_, axis=0)
            log("road surface: the loop's lines: none %.1f km, centre line %.1f km, all %.1f km" % tuple((lvl_ == v_).sum() * step / 1000 for v_ in (0, 1, 2)))
    except Exception as e:  # noqa
        log("paint plan skipped:", e)
        lvl_ = None
    if TC.T.get("plain_refs") or lvl_ is not None:
        plain = np.array([r_ in (TC.T.get("plain_refs") or ()) for r_ in ref_at])
        if lvl_ is not None:
            plain = lvl_ == 1
        elif det_prep is not None'''),
('''", ".join(TC.T["plain_refs"])))
''','''", ".join(TC.T.get("plain_refs") or ("paint_plan",))))
'''),
('''        on_ring |= arc_
    if on_ring.any():
''','''        on_ring |= arc_
    if lvl_ is not None:
        on_ring |= lvl_ == 0
    if on_ring.any():
''')])
