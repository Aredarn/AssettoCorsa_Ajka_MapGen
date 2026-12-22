def rep(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:90])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8", newline="\n").write(s)
rep("bridges_auto.py", [('''# --------------------------------------------------------------------------------------------- heights''',
'''def ends(S):
    """every deck end as (end point, direction into the deck, half width of the asphalt there, height)"""
    out = []
    for d in S.get("decks") or ():
        if d.get("z") is None:
            continue
        P = np.asarray(d["P"], float)
        for p, q, z in ((P[0], P[1], d["z"][0]), (P[-1], P[-2], d["z"][-1])):
            r = np.hypot(S["sx"] - p[0], S["sy"] - p[1])
            j = int(np.argmin(r))
            h = max(d["w"] / 2, float(S["shw"][j]) if r[j] < 3.0 else 0.0)
            out.append((p, (q - p) / max(float(np.hypot(*(q - p))), 1e-9), h, float(z)))
    return out


def past_end(S, Q, zf):
    """v101: which of the points Q lie on a deck or beside its end, at the deck's own height (zf(points) = the height of what
    would be drawn there). The pavement band and the kerb run round a street's outline, and at a deck the outline is
    the street's square end: they lay right across the carriageway (road 8 and road 73 on Veszprem's ring)"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    e, zd, _ = deck_dist(S, Q)
    hit, z = e < EDGE + 0.2, np.where(e < EDGE + 0.2, zd, 0.0)
    for p, u, h, ze in ends(S):
        v = Q - p
        a, o = v @ u, np.abs(v[:, 0] * -u[1] + v[:, 1] * u[0])
        k = (a > -0.2) & (a < h + 6.0) & (o < h + 3.2) & ~hit
        hit |= k
        z[k] = ze
    i = np.nonzero(hit)[0]
    if len(i):
        hit[i] = np.abs(np.asarray(zf(Q[i])) - z[i]) < 2.5          # (not what belongs to the road under the deck)
    return hit


# --------------------------------------------------------------------------------------------- heights''')])
rep("roadnet.py", [('''    # the band's triangles alternate between the kerb's side and the outer side: cut one by one they left a saw blade
''', '''    if S.get("decks"):
        import bridges_auto as BA_
        i_ = np.nonzero(ok)[0]
        off_ = i_[BA_.past_end(S, cen[i_], lambda q: surface(S, q))]
        ok[off_] = False
        B.notes["footpath_off_decks"] = B.notes.get("footpath_off_decks", 0) + len(off_)
    # the band's triangles alternate between the kerb's side and the outer side: cut one by one they left a saw blade
'''), ('''    nk = ng = 0
    km = gm = 0.0
''', '''    nk = ng = 0
    km = gm = 0.0
    import bridges_auto as BA_
    dends = BA_.ends(S)
'''), ('''            s = np.r_[0.0, np.cumsum(ds)]
            m = len(L)
''', '''            # v101: no kerb and no worn edge across the square end where a bridge's deck carries on
            sqe = np.zeros(len(L), bool)
            Pm = (P + np.roll(P, -1, axis=0)) / 2
            for p_, u_, h_, z_ in dends:
                if not (np.abs(P[:, :2] - p_).max(1) < h_ + 3.0).any():
                    continue
                v_ = Pm[:, :2] - p_
                sqe |= (en @ u_ > 0.35) & (v_ @ u_ > -1.6) & (v_ @ u_ < 1.0) & \\
                    (np.abs(v_[:, 0] * -u_[1] + v_[:, 1] * u_[0]) < h_ + 0.6) & (np.abs(Pm[:, 2] + zb_ - z_) < 1.5)
            if sqe.any():
                B.notes["kerb_off_deck_ends_m"] = round(B.notes.get("kerb_off_deck_ends_m", 0.0) + float(ds[sqe].sum()), 1)
            s = np.r_[0.0, np.cumsum(ds)]
            m = len(L)
'''), ('''            on = (fk[:-1] > 0.04) & (fk[1:] > 0.04) & valid
''', '''            on = (fk[:-1] > 0.04) & (fk[1:] > 0.04) & valid & ~sqe
'''), ('''            off = valid & (fk[:-1] <= 0.04)''', '''            off = valid & ~sqe & (fk[:-1] <= 0.04)''')])
