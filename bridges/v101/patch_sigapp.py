s=open("junctions.py",encoding="utf-8").read()
old='''    for px, py in S.get("signal_pts") or ():
        if any(math.hypot(px - a, py - b) < 25.0 for a, b in done):
            continue
        k, d = idx_.query(px, py, 2)
        if k is None or d > 12.0:
            continue
        done.append((px, py))
        c = np.array([px, py])
        apps, Rj = [], 6.0
        for n, w in enumerate(S["ways"]):
            dd = np.hypot(w["P"][:, 0] - px, w["P"][:, 1] - py)
            j = int(np.argmin(dd))
            if dd[j] > 7.0 or w["cls"] == "cycleway":
                continue
            Rj = max(Rj, w["w"] / 2 + 4.0)
            apps += [(n, j, -1), (n, j, 1)]
        for n, j, sgn in apps:
            w = S["ways"][n]
            P = w["P"]
            dd = np.hypot(P[:, 0] - px, P[:, 1] - py)
            ix = np.arange(j, -1, -1) if sgn < 0 else np.arange(j, len(P))
            far = ix[dd[ix] >= Rj + 1.0]
            if not len(far) or dd[ix[-1]] < Rj + 6.0 or (w.get("oneway") and sgn > 0):
                continue
'''
new='''    # v101 (the driver: "the junction with lights should be nicer and truer"): OSM puts a traffic_signals node on each
    # stop line of a big junction; only the first node of each 25 m was looked at and only the ways through it, so
    # Ajka's 4-arm junctions got 1-2 approaches. Now the nodes of one junction (within 45 m of each other) are one
    # junction: every way through any of them, the arms measured from their middle.
    pts = []
    for px, py in S.get("signal_pts") or ():
        k, d = idx_.query(px, py, 2)
        if k is not None and d <= 12.0:
            pts.append((float(px), float(py)))
    groups = []
    for p in pts:
        hit = [g for g in groups if any(math.hypot(p[0] - a, p[1] - b) < 45.0 for a, b in g)]
        for g in hit:
            groups.remove(g)
        groups.append(sum(hit, []) + [p])
    for g in groups:
        G = np.asarray(g, float)
        px, py = (float(v) for v in G.mean(0))
        rc = float(np.hypot(*(G - G.mean(0)).T).max())
        done.append((px, py))
        apps, Rj = [], 6.0 + rc
        for n, w in enumerate(S["ways"]):
            dn = np.min([np.hypot(w["P"][:, 0] - a, w["P"][:, 1] - b) for a, b in g], axis=0)
            j = int(np.argmin(dn))
            if dn[j] > 7.0 or w["cls"] == "cycleway":
                continue
            Rj = max(Rj, w["w"] / 2 + 4.0 + rc)
            apps += [(n, j, -1), (n, j, 1)]
        for n, j, sgn in apps:
            w = S["ways"][n]
            P = w["P"]
            dd = np.hypot(P[:, 0] - px, P[:, 1] - py)
            ix = np.arange(j, -1, -1) if sgn < 0 else np.arange(j, len(P))
            far = ix[dd[ix] >= Rj + 1.0]
            if len(far):                                   # (the arm beyond the junction, not a bend back into it)
                far = far[: int(np.argmax(np.r_[np.diff(far) != (1 if sgn > 0 else -1), True])) + 1]
            if not len(far) or dd[ix[-1]] < Rj + 6.0 or (w.get("oneway") and sgn > 0):
                continue
'''
assert s.count(old)==1
s=s.replace(old,new)
open("junctions.py","w",encoding="utf-8").write(s); print("ok")
