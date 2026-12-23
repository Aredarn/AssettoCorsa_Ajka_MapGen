p='mainroads.py'; s=open(p,encoding='utf8').read()
a="""    log("main roads: %d height lines over whole roads, %d samples; %d dips of the ground model bridged; %.1f km moved by photo heights" % ("""
assert s.count(a)==1
s=s.replace(a,"""    mask, z = _slips(ways, off, mask, z, zc, log)
"""+a)
a="def heights(S, mask, z, zfun, near_loop,"
s=s.replace(a,'''def _slips(ways, off, mask, z, zc, log=print, gap=5.0, most=2.0):
    """v103: a slip lane passing close beside a roundabout lies at the ring's height there. Each was fitted by itself, and where their edges are drawn as one
    surface the ground stood 1.3 m askew between them (road 73 south of Veszprem, (31716,-2638))"""
    ring = [n for n, w in enumerate(ways) if w.get("ring") and len(w["P"]) > 1]
    if not ring:
        return mask, z
    R = np.vstack([np.asarray(ways[n]["P"], float) for n in ring])
    RZ = np.concatenate([np.where(mask[off[n]:off[n + 1]], z[off[n]:off[n + 1]], zc[off[n]:off[n + 1]]) for n in ring])
    RH_ = np.concatenate([np.full(len(ways[n]["P"]), ways[n]["w"] / 2) for n in ring])
    cnt, big, at = 0, 0.0, None
    for n, w in enumerate(ways):
        if not w["cls"].endswith("_link") or w.get("ring") or w.get("bridge") or w.get("dual") or not w.get("oneway") or len(w["P"]) < 3:
            continue
        P = np.asarray(w["P"], float)
        if ((R.max(0) < P.min(0) - 25) | (R.min(0) > P.max(0) + 25)).any():
            continue
        z0 = np.where(mask[off[n]:off[n + 1]], z[off[n]:off[n + 1]], zc[off[n]:off[n + 1]])
        for k, p in enumerate(P):
            if mask[off[n] + k]:
                continue
            q = np.hypot(*(R - p).T) - RH_ - w["w"] / 2
            j = int(q.argmin())
            if q[j] < gap and abs(RZ[j] - z0[k]) < most:
                mask[off[n] + k], z[off[n] + k] = True, RZ[j]
                cnt += 1
                if abs(RZ[j] - z0[k]) > big:
                    big, at = abs(RZ[j] - z0[k]), p
    if cnt:
        log("main roads: slip lanes beside roundabouts laid at the ring's height: %d samples, moved by up to %.2f m%s" % (cnt, big, " at (%.0f, %.0f)" % tuple(at) if at is not None else ""))
    return mask, z


'''+a)
open(p,'w',encoding='utf8',newline='').write(s)
