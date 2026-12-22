import ast
def rep(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:100]); s = s.replace(a, b)
    ast.parse(s); open(f, "w", encoding="utf-8", newline="\n").write(s); print("ok", f)
# --- main road heights: chains through decks
rep("mainroads.py", [('''            nb.setdefault((n1, e1), []).append((c, n2, e2))
''', '''            nb.setdefault((n1, e1), []).append((c, n2, e2))
    # over a deck of its own (bridges_auto cut it out of the way): from the piece before it to the piece behind it
    for d in S.get("decks") or ():
        D = np.asarray(d["P"], float)
        ends = []
        for p, u in ((D[0], D[0] - D[-1]), (D[-1], D[-1] - D[0])):
            u = u / max(float(np.hypot(*u)), 1e-9)
            best = None
            for n in range(len(ways)):
                if not ok(n):
                    continue
                for e in (0, 1):
                    q = ways[n]["P"][0 if e == 0 else -1]
                    if abs(q[0] - p[0]) + abs(q[1] - p[1]) > 4.0:
                        continue
                    v = (ways[n]["P"][1] if e == 0 else ways[n]["P"][-2]) - q
                    c = float(v @ u) / max(float(np.hypot(*v)), 1e-9)
                    if c > 0.6 and (best is None or c > best[0]):
                        best = (c, n, e)
            ends.append(best)
        if None not in ends and ends[0][1] != ends[1][1]:
            nb.setdefault((ends[0][1], ends[0][2]), []).append((3.0, ends[1][1], ends[1][2]))
''')])
s = open("mainroads.py", encoding="utf-8").read()
a = '''    done_p, done_z, done_h = [], [], []
'''
assert s.count(a) == 1
s = s.replace(a, '''    done_p, done_z, done_h = [], [], []
    for n, w in enumerate(ways):                              # (a dual carriageway has its line already: dual.pins)
        if w.get("dual") and mask[off[n]:off[n + 1]].all():
            done_p.append(np.asarray(w["P"], float)); done_z.append(z[off[n]:off[n + 1]]); done_h.append(np.full(len(w["P"]), w["w"] / 2))
''')
# steepness a real road of that rank may have in a dip
s = s.replace('def _dips(s, d, bad, keepout):', 'def _dips(s, d, bad, keepout, SIDE=SIDE):').replace("hit, top = _dips(g, d, br, keepout)", "hit, top = _dips(g, d, br, keepout, {5: 0.045, 4: 0.045, 3: 0.06, 2: 0.10}[rk])")
ast.parse(s); open("mainroads.py", "w", encoding="utf-8", newline="\n").write(s)
# --- dual: the ring's corridor
rep("dual.py", [('''        # v101: a road under a dual carriageway's bridge''', '''        f2 = os.path.join(HERE, "cache_shared", "dual_ring.json")       # v102: Veszprem's ring (bridges/v102/mkring.py)
        if os.path.exists(f2):
            for c in json.load(open(f2)):
                P = np.array(c["P"])
                _C.append(dict(P=P, n=_normal(P), L=_arc(P), sep=np.array(c["sep"]), z=np.array(c["z"]), ring_road=True,
                               ways={int(k): float(v) for k, v in c["ways"].items()}, meet=c["meet"]))
        # v101: a road under a dual carriageway's bridge'''),
 ('''        if w.get("dual"):
            h, ok = heights(w["P"])
            z[a:b]''', '''        if w.get("dual") or w.get("aux"):
            h, ok = heights(w["P"])
            z[a:b]'''),
 ('''        if w.get("dual") or len(w["P"]) < 2 or w["cls"] == "cycleway":
            continue
        P = np.asarray(w["P"], float).copy()''', '''        if w.get("dual") or w.get("aux") or len(w["P"]) < 2 or w["cls"] == "cycleway":
            continue
        P = np.asarray(w["P"], float).copy()''')])
# --- streets: sections, extra lanes, flares in the paint, separators where they are
rep("streets.py", [('''    import dual as DU_
    DU_.apply(ways, log=log)                           # dual carriageways: both sides on one smooth axis
''', '''    import dual as DU_
    import mainroads as MR_
    MR_.sections(ways, log=log)                        # v102: one cross-section along a main road
    lanes0_ = {w["id"]: int(w.get("lanes") or 0) for w in ways}
    DU_.apply(ways, log=log)                           # dual carriageways: both sides on one smooth axis
    ways += MR_.extra_lanes(ways, lanes0_, log=log)
'''),
 ('''                                     lanes=_lanes(t) if cls in MARKED else 0,
''', '''                                     lanes=_lanes(t) if cls in MARKED else 0, lanes_f=_int(t.get("lanes:forward")), lanes_b=_int(t.get("lanes:backward")),
'''),
 ('''def _width(t, cls):
''', '''def _int(v):
    try:
        return max(0, int(float(str(v).split(";")[0])))
    except (TypeError, ValueError):
        return 0


def _split_at(w):
    """v102: where the line between the two directions lies on a two-way carriageway, -1 (right edge) .. +1 (left edge)"""
    n_ = int(w.get("lanes") or 0)
    f_, b_ = int(w.get("lanes_f") or 0), int(w.get("lanes_b") or 0)
    if n_ < 3:
        return 0.0
    if f_ and not b_:
        b_ = n_ - f_
    if b_ and not f_:
        f_ = n_ - b_
    if not f_ or not b_ or f_ + b_ != n_:
        return 0.0 if n_ % 2 == 0 else 1.0 / 3.0
    return -1.0 + 2.0 * f_ / n_


def _width(t, cls):
'''),
 ('''                t_ = np.clip((s if e_ == 0 else s[-1] - s) / NETp.TAPER, 0.0, 1.0)
                hv = np.minimum(hv, h_ + (half - h_) * t_ * t_ * (3 - 2 * t_))
''', '''                t_ = np.clip((s if e_ == 0 else s[-1] - s) / NETp.TAPER, 0.0, 1.0)
                hv = np.minimum(hv, h_ + (half - h_) * t_ * t_ * (3 - 2 * t_))
        import mainroads as MR_
        mr_ = MR_.on() and NETp is not None
        mid_ = np.zeros(len(s))                              # v102: the line between the directions slides over along a taper
        if mr_:
            hv = MR_.half_along(S, n, s)
            for n1_, e1_, n2_, e2_ in S.get("cont", ()):
                if n1_ == n and (n, e1_) in S.get("flare", {}):
                    to_ = _split_at(S["ways"][n2_]) * (1.0 if e1_ != e2_ else -1.0)
                    fl_ = S["flare"][(n, e1_)]
                    if to_ and abs(S["ways"][n2_]["w"] / 2 - fl_[0]) < 0.01:
                        t_ = np.clip((s if e1_ == 0 else s[-1] - s) / fl_[1], 0.0, 1.0)
                        mid_ = np.where(t_ < 1.0, to_ * (1 - t_ * t_ * (3 - 2 * t_)), mid_)
'''),
 ('''            if nl_ == 3:                                   # 2+1: the line between the single lane and the pair
''', '''            if mr_ and nl_ >= 3:                           # v102: a solid line between the directions, broken ones between lanes
                sp0_ = _split_at(w)
                lines += [(sp0_, 0.12, False, True)] + [(-1.0 + 2.0 * k_ / nl_, 0.12, True, True) for k_ in range(1, nl_) if abs(-1.0 + 2.0 * k_ / nl_ - sp0_) > 0.05]
            elif nl_ == 3:                                   # 2+1: the line between the single lane and the pair
'''),
 ('''                Q = C + nrm * (off if off == 0.0 else np.sign(off) * (hv - 0.3)[:, None])
''', '''                Q = C + nrm * (off if off == 0.0 else np.sign(off) * (hv - 0.3)[:, None])
                if off == 0.0 and mid_.any():
                    Q = C + nrm * (mid_ * (hv - 0.3))[:, None]
''')])
# --- roadnet: long tapers
rep("roadnet.py", [('''    S["narrow"] = narrow
''', '''    S["narrow"] = narrow
    import mainroads as MR_
    MR_.flares(S, narrow, log=log)                     # v102: a long taper where the lanes change, on the narrower side
'''), ('''                    hv = np.minimum(hv, narrow[(n, e)] + (ways[n]["w"] / 2 - narrow[(n, e)]) * t * t * (3 - 2 * t))
''', '''                    hv = np.minimum(hv, narrow[(n, e)] + (ways[n]["w"] / 2 - narrow[(n, e)]) * t * t * (3 - 2 * t))
            if S.get("flare"):
                hv = MR_.half_along(S, n, sv)
''')])
# --- build_track: the height lines of the main roads
rep("build_track.py", [('''                tp0_, tp1_ = _DU.pins(S_st, tp0_, tp1_, log=log)      # (dual carriageways: both sides at one height)
''', '''                tp0_, tp1_ = _DU.pins(S_st, tp0_, tp1_, log=log)      # (dual carriageways: both sides at one height)
                import mainroads as _MR
                mr_m_ = None
                if _MR.on():                                          # v102: whole main roads on one engineered line
                    mr_m_, mr_z_ = _MR.heights(S_st, tp0_ | pins_[0], np.where(tp0_, tp1_, pins_[1]), zfun_st,
                                               lambda P_: nearest_many(kd, np.asarray(P_, float)), hw, planes=planes_, rail=det_prep.get("railway"), log=log)
                    a_ = 0
                    for w_ in S_st["ways"]:                           # (the bridges' ramps start from it, and may leave it)
                        b_ = a_ + len(w_["P"])
                        w_["z"] = np.where(mr_m_[a_:b_], mr_z_[a_:b_], np.asarray(w_["z"], float))
                        a_ = b_
'''), ('''                                      loop=(np.c_[x, y], np.asarray(zr, float)))
            except Exception as e:  # noqa
''', '''                                      loop=(np.c_[x, y], np.asarray(zr, float)))
                if mr_m_ is not None:
                    tp1_ = np.where(tp0_, tp1_, mr_z_)
                    tp0_ = tp0_ | mr_m_
            except Exception as e:  # noqa
''')])
# --- signs
rep("city.py", [('''def sign(B, p, face, faces, h_top=2.4, size=0.65, post=True):
''', '''def sign(B, p, face, faces, h_top=2.4, size=0.65, post=True, src="rule", **info):
    """v102: with a sign plan (signplan.py) signs are asked for first and put up together at the end"""
    import signplan as SP_
    if SP_.on() and not any(f in ("det_busstop",) for f in faces) and src != "now":
        SP_.ask(B, p, face, faces, h_top, size, post, src, info)
        return
    _sign_draw(B, p, face, faces, h_top, size, post)


def _sign_draw(B, p, face, faces, h_top=2.4, size=0.65, post=True):
'''),
 ('''                sign(B, c - nrm * (half + 0.8) - t * 2.6, -t, ["det_sign_crossing"])
                sign(B, c + nrm * (half + 0.8) + t * 2.6, t, ["det_sign_crossing"])
''', '''                sign(B, c - nrm * (half + 0.8) - t * 2.6, -t, ["det_sign_crossing"], zebra=zb["src"], way=S["ways"][zb["n"]])
                if not S["ways"][zb["n"]].get("oneway"):
                    sign(B, c + nrm * (half + 0.8) + t * 2.6, t, ["det_sign_crossing"], zebra=zb["src"], way=S["ways"][zb["n"]])
'''),
 ('''        sign(B, q, -t_in, ["det_sg_yield"])               # (little streets: the line alone)
''', '''        sign(B, q, -t_in, ["det_sg_yield"], way=w, main=S["ways"][main])               # (little streets: the line alone)
'''),
 ('''                sign(B, q, -t_in, ["det_sg_stop" if is_stop else "det_sg_yield"])
''', '''                sign(B, q, -t_in, ["det_sg_stop" if is_stop else "det_sg_yield"], way=w, main="loop" if kind == "loop" else X.way(other))
'''),
 ('''        u = -half + 0.45                                                    # zebra, whole width
''', '''        u = -half + 0.45 if ap.get("zebra", True) else half                 # zebra, whole width (v102: only where the map has one)
'''),
 ('''        for sd in (1.0, -1.0):                                              # pedestrian signals at the zebra ends
''', '''        for sd in (1.0, -1.0) if ap.get("zebra", True) else ():             # pedestrian signals at the zebra ends
''')])
rep("junctions.py", [('''    out += [a["z"] for a in signal_approaches(S)]
''', '''    import mainroads as MR_
    apps_ = signal_approaches(S)
    if MR_.on():                                               # v102: at the lights a zebra only on the arms where the map has a crossing (seven of
        cn_ = [(p[0], p[1]) for p in S.get("cross_nodes") or ()]       # them lay round the 8 / 77 junction in the fields)
        for a in apps_:
            a["zebra"] = any(math.hypot(a["z"]["c"][0] - x_, a["z"]["c"][1] - y_) < a["half"] + 9.0 if "half" in a else
                             math.hypot(a["z"]["c"][0] - x_, a["z"]["c"][1] - y_) < a["z"]["half"] + 9.0 for x_, y_ in cn_)
        extra = []
    out += [a["z"] for a in apps_ if a.get("zebra", True)]
''')])
s = open("detail_build.py", encoding="utf-8").read()
def r(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:100]); s = s.replace(a, b)
r('''                face = -1.0 if side < 0 else 1.0
                back = "det_signback"
''', '''                face = -1.0 if side < 0 else 1.0
                import signplan as SP_
                if SP_.on():                                       # v102: asked for; signplan.flush decides
                    import city as CTp_
                    CTp_.sign(self, np.array([self.cx[k] + self.nx[k] * lat, self.cy[k] + self.ny[k] * lat]), (self.tx[k] * face, self.ty[k] * face),
                              ["det_sg_" + key], h_top=zb_ + h_, size=w_, src="photo")
                    sign_keys.add(key)
                    continue
                back = "det_signback"
''')
r('''                CT_.sign(self, np.array([qx, qy]), face, ["det_sg_" + key], h_top=zb_ + h_, size=w_)
''', '''                CT_.sign(self, np.array([qx, qy]), face, ["det_sg_" + key], h_top=zb_ + h_, size=w_, src="photo")
''')
r('''                self.board("det_priority", "det_signback", k, math.copysign(self.sign_offset, lat), face, 0.6, 0.6, 1.9, posts=1)
''', '''                import signplan as SP_
                if SP_.on():
                    import city as CTp_
                    la_ = math.copysign(self.sign_offset, lat)
                    CTp_.sign(self, np.array([self.cx[k] + self.nx[k] * la_, self.cy[k] + self.ny[k] * la_]), (self.tx[k] * face, self.ty[k] * face), ["det_priority"], h_top=2.5, size=0.6)
                    n += 1
                    continue
                self.board("det_priority", "det_signback", k, math.copysign(self.sign_offset, lat), face, 0.6, 0.6, 1.9, posts=1)
''')
r('''    B.crosses_memorials(data["items"])
    B.fences(data["fences"])
''', '''    import signplan as SPf_
    SPf_.flush(B)
    B.crosses_memorials(data["items"])
    B.fences(data["fences"])
''')
ast.parse(s); open("detail_build.py", "w", encoding="utf-8", newline="\n").write(s); print("ok detail_build")
rep("veszprem_cfg.py", [('''    mly_altitude=True, snap_roundabouts=True,''', '''    main_roads=True, sign_plan=True,          # v102: mainroads.py, signplan.py
    mly_altitude=True, snap_roundabouts=True,''')])
