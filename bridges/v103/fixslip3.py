p='mainroads.py'; s=open(p,encoding='utf8').read(); i=s.index("def slips("); j=s.index("def heights(",i)
new='''def slips(S, pins, log=print, gap=5.0, most=3.0, gap_main=1.5, most_main=1.8):
    """v103: a slip lane passing close beside a roundabout lies at the ring's height there. Each was fitted by itself, and where their edges are drawn as one
    surface the ground stood 1.3 m askew between them (road 73 south of Veszprem, (31716,-2638)). The same where a slip road runs along the edge of a main road:
    8313 at road 8 had a hump of 1.2 m in the mouth (22853,1689). Called with the finished heights -> pins for one more solve, or None"""
    if not on():
        return None
    ways = S["ways"]
    off = np.cumsum([0] + [len(w["P"]) for w in ways])
    mask, z = np.array(pins[0], bool), np.array(pins[1], float)
    zc = np.concatenate([np.asarray(w["z"], float) for w in ways])
    A, B, AZ, BZ, HW, RG = [], [], [], [], [], []
    for n, w in enumerate(ways):
        rg = bool(w.get("ring"))
        if len(w["P"]) < 2 or not (rg or (w["cls"] in MAIN and not w.get("bridge"))):
            continue
        P, q = np.asarray(w["P"], float), zc[off[n]:off[n + 1]]
        A.append(P[:-1]); B.append(P[1:]); AZ.append(q[:-1]); BZ.append(q[1:])
        HW.append(np.full(len(P) - 1, w["w"] / 2)); RG.append(np.full(len(P) - 1, rg))
    if not A:
        return None
    A, B, AZ, BZ, HW, RG = np.vstack(A), np.vstack(B), np.concatenate(AZ), np.concatenate(BZ), np.concatenate(HW), np.concatenate(RG)
    D = B - A
    L2 = np.maximum((D ** 2).sum(1), 1e-9)
    cnt, big, at = [0, 0], [0.0, 0.0], [None, None]
    for n, w in enumerate(ways):
        if not w["cls"].endswith("_link") or w.get("ring") or w.get("bridge") or w.get("dual") or not w.get("oneway") or len(w["P"]) < 3:
            continue
        P = np.asarray(w["P"], float)
        near = ((np.maximum(A, B) > P.min(0) - 25) & (np.minimum(A, B) < P.max(0) + 25)).all(1)
        if not near.any():
            continue
        a, d, l2, az, bz, hw_, rg_ = A[near], D[near], L2[near], AZ[near], BZ[near], HW[near], RG[near]
        for k, p in enumerate(P):
            if mask[off[n] + k]:
                continue
            t = np.clip(((p - a) * d).sum(1) / l2, 0.0, 1.0)
            q = np.hypot(*(a + d * t[:, None] - p).T) - hw_ - w["w"] / 2
            q = np.where(rg_, q - gap, q - gap_main)           # (< 0: beside it)
            zz = az + (bz - az) * t
            ok = (q < 0.0) & (np.abs(zz - zc[off[n] + k]) < np.where(rg_, most, most_main))
            if not ok.any():
                continue
            j = int(np.where(ok, q - 100.0 * rg_, 1e9).argmin())
            g = int(not rg_[j])
            mask[off[n] + k], z[off[n] + k] = True, zz[j]
            cnt[g] += 1
            if abs(zz[j] - zc[off[n] + k]) > big[g]:
                big[g], at[g] = abs(zz[j] - zc[off[n] + k]), p
    if not sum(cnt):
        return None
    for g, nm in enumerate(("beside roundabouts laid at the ring's height", "along main roads laid at their height")):
        if cnt[g]:
            log("main roads: slip lanes %s: %d samples, moved by up to %.2f m%s" % (nm, cnt[g], big[g], " at (%.0f, %.0f)" % tuple(at[g]) if at[g] is not None else ""))
    return mask, z


'''
s=s[:i]+new+s[j:]; open(p,'w',encoding='utf8',newline='').write(s)
