def sub(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:80])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8").write(s)
sub("streets.py", [('''        if w["cls"] != "cycleway":
            keep.append(w)
            continue
        gaps = np.full(len(w["P"]), 99.0)
''', '''        if w["cls"] != "cycleway":
            keep.append(w)
            continue
        if any(BA_._segx(d["P"], w["P"]) for d in dks):
            keep.append(w)                                 # (v101: under a road's bridge, not beside the road)
            continue
        gaps = np.full(len(w["P"]), 99.0)
'''),
('''    CP = np.vstack([w["P"] for w in car])
    CW = np.concatenate(''', '''    import bridges_auto as BA_
    dks = [w for w in car if w.get("deck")]
    CP = np.vstack([w["P"] for w in car])
    CW = np.concatenate(''')])
sub("bridges_auto.py", [
('''                    cl = 3.2 if w["cls"] == "cycleway" else CLEAR_ROAD
''', '''                    cl = 3.2 if w["cls"] == "cycleway" else CLEAR_ROAD
                    if w["cls"] == "cycleway" and "path" in (decks[kd].get("over") or ()):
                        sink.append((n, j, u, kd, i, t, cl))       # v101: the path goes down under the road, the road stays
                        txt.append("cycleway way %s at %.1f m" % (w["id"], zu))
                        continue
'''),
('''            zk = zd.get(kd, {})
            if i not in zk or i + 1 not in zk or n not in ixw or mask[off[n] + j]:
                continue
''', '''            zk = zd.get(kd, {})
            pc_, E_, ix_ = pcs, E, ixw
            if ways[n]["cls"] == "cycleway":
                pc_ = [("w", m, np.asarray(w_["P"], float)) for m, w_ in enumerate(ways) if w_["cls"] == "cycleway" and len(w_["P"]) >= 2]
                E_ = np.array([p for q in pc_ for p in (q[2][0], q[2][-1])])
                ix_ = {q[1]: q_ for q_, q in enumerate(pc_)}
            if i not in zk or i + 1 not in zk or n not in ix_ or mask[off[n] + j]:
                continue
'''),
('''                P2, r2, s2 = samples(_line(pcs, E, ixw[n], 120.0))
''', '''                P2, r2, s2 = samples(_line(pc_, E_, ix_[n], 120.0), pc_)
'''),
('''    def samples(seq):
        pts, ref = [], []
        for j, rv in seq:
            kind, n, P = pcs[j]
''', '''    def samples(seq, pc=None):
        pts, ref = [], []
        for j, rv in seq:
            kind, n, P = (pc or pcs)[j]
'''),
('''                log("   %s %s dips %.1f m under it: %s" % (ways[n]["cls"], ways[n]["id"], zw - zt, m2))
''', '''                log("   %s %s dips %.1f m under it: %s" % (ways[n]["cls"], ways[n]["id"], zw - zt, m2))
            if ways[n]["cls"] == "cycleway":
                decks[kd]["floor"] = min(zt, zw)           # (clamp_terrain: the ground under the deck down to it)
'''),
('''    zp = np.where(hit, zd - THICK - 0.5, zp)
''', '''    zp = np.where(hit, zd - THICK - 0.5, zp)
    for d in dk:                                       # v101: over a path / stream: open under it, 1:1.5 slopes at its ends
        if d.get("floor") is None:
            continue
        P = np.asarray(d["P"], float)
        near = ((pts > P.min(0) - 12) & (pts < P.max(0) + 12)).all(1)
        L = _arc(P)
        u = (P[-1] - P[0]) / max(float(np.hypot(*(P[-1] - P[0]))), 1e-9)
        a = (pts - P[0]) @ u
        o = np.abs((pts - P[0]) @ np.array([-u[1], u[0]])) - d["w"] / 2
        e2 = np.minimum(a, L[-1] - a)
        zf = np.maximum(d["floor"] - 0.1, float(np.min(d["z"])) - THICK - 0.5 - np.maximum(e2 - 1.0, 0.0) / 1.5)
        k = near & (e2 > 0.6) & (o < 7.0) & (zp > zf)
        zp = np.where(k, zf, zp)
        log("bridge %s: the ground under it opened down to %.1f m (%d points)" % (d["ids"], d["floor"], int(k.sum())))
'''),
])
print("ok")
