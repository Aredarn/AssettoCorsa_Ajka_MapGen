import ast
def rep(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:90])
        s = s.replace(a, b)
    ast.parse(s)
    open(f, "w", encoding="utf-8", newline="\n").write(s); print("ok", f)
rep("ajka_landmarks.py", [('''        P = _ccw(np.c_[np.ravel(x), np.ravel(y)])
        if t["kind"] == "vmk":
''', '''        P = _ccw(np.c_[np.ravel(x), np.ravel(y)])
        # (v101: traced by hand on a photo: a wall stood half a metre in the lane beside it)
        Q_ = B._push_off(P, 0.6)
        if Q_ is not None and abs(float(np.ptp(Q_[:, 0]) - np.ptp(P[:, 0]))) < 0.01:
            P = Q_
        if t["kind"] == "vmk":
'''), ('''        c = e + out * 2.2
        B.g.box("det_lm_parapet", (c[0], c[1], floor), (3.2, 3.0''', '''        for o_ in (2.2, 1.8, 1.4, 1.0, 0.6):          # (v101: its corner not over the service road beside it)
            c = e + out * o_
            if min(B.road_dist(float(q[0]), float(q[1])) for q in (c + out * 1.5 - d * 1.6, c + out * 1.5, c + out * 1.5 + d * 1.6)) > B.hw + 0.25:
                break
        B.g.box("det_lm_parapet", (c[0], c[1], floor), (3.2, 3.0''')])
