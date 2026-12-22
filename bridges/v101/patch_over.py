def sub(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:80])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8").write(s)
sub("roadnet.py", [
('''    # ease every corner (a small Gaussian on the distance field), then back to the tile itself
''', '''    # v101: a street that passes over the loop on a bridge does not join it: no corner curves down to the loop beside
    # its abutments (a black wall of asphalt from the deck's end to the road under it, Marko)
    for cx_, cy_, r_ in net.get("over") or ():
        if xs[0] - r_ < cx_ < xs[-1] + r_ and ys[0] - r_ < cy_ < ys[-1] + r_:
            m_ = np.hypot(xs[None, :] - cx_, ys[:, None] - cy_) < r_
            F = np.where(m_, np.maximum(F, Pl), F)
    # ease every corner (a small Gaussian on the distance field), then back to the tile itself
'''),
('''    net["med"] = np.vstack(md_) if md_ else np.zeros((0, 3))
''', '''    net["med"] = np.vstack(md_) if md_ else np.zeros((0, 3))
    import bridges_auto as BA_
    net["over"] = BA_.over_loop(S, L["x"], L["y"], 14.0)
    if net["over"]:
        log("road network: %d bridges over the loop road, kept off it" % len(net["over"]))
'''),
])
sub("bridges_auto.py", [
('''def pins(S, mask, z, rail=None''', '''def over_loop(S, lx, ly, extra):
    """v101: [(x, y, radius)] round every deck of the streets that crosses the loop road; radius = half the deck + extra"""
    LP, out = np.c_[np.asarray(lx, float), np.asarray(ly, float)], []
    for d in S.get("decks") or ():
        Pk = np.asarray(d["P"], float)
        Lk = _arc(Pk)
        for sc, _, _ in under_loop(Pk, Lk, (LP, np.zeros(len(LP))), 4.0):
            out.append((float(np.interp(sc, Lk, Pk[:, 0])), float(np.interp(sc, Lk, Pk[:, 1])),
                        max(sc, float(Lk[-1]) - sc) + extra))
    return out


def pins(S, mask, z, rail=None'''),
('''        for d in decks:
            Pk = np.asarray(d["P"], float)
            Lk = _arc(Pk)
            for sc, _, _ in under_loop(Pk, Lk, loop, hw):
                S.setdefault("over_loop", []).append((float(np.interp(sc, Lk, Pk[:, 0])), float(np.interp(sc, Lk, Pk[:, 1])),
                                                      Lk[-1] / 2 + 45.0))
''', '''        S.setdefault("over_loop", []).extend(over_loop(S, loop[0][:, 0], loop[0][:, 1], 45.0))
'''),
('''        _strip(g, "det_concrete", C + N * (hw - 0.15)[:, None], C - N * (hw - 0.15)[:, None], zs - THICK, zs - THICK, s)
        for k, sg in ((0, -1.0), (-1, 1.0)):                    # abutments''',
'''        # (seen from below only: one face, its normal down)
        a_, b_ = C + N * (hw - 0.15)[:, None], C - N * (hw - 0.15)[:, None]
        V_ = np.vstack([np.c_[a_, zs - THICK], np.c_[b_, zs - THICK]])
        q_, m_ = np.arange(len(s) - 1), len(s)
        F_ = np.vstack([np.c_[q_, q_ + 1, q_ + 1 + m_], np.c_[q_, q_ + 1 + m_, q_ + m_]])
        up_ = np.cross(V_[F_[:, 1]] - V_[F_[:, 0]], V_[F_[:, 2]] - V_[F_[:, 0]])[:, 2] > 0
        F_[up_] = F_[up_][:, [0, 2, 1]]
        g.add("det_concrete", V_, F_, V_[:, :2] / 3.0, "vis")
        for k, sg in ((0, -1.0), (-1, 1.0)):                    # abutments'''),
])
print("ok")
