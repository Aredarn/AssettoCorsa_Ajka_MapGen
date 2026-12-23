def edit(f,pairs):
    s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
    for a,b in pairs:
        a,b=a.replace("\n",nl),b.replace("\n",nl); assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
edit("mainroads.py",[('''def heights(S, mask, z, zfun, near_loop''','''def _twins(ways, off, z, fixed, log=print):
    """v103: the two directions of a street mapped as two one-way lines close together are ONE surface: they get one height (Balatonfured, road 71:
    half a metre of step down the middle of the asphalt). dual.py's corridors have theirs already"""
    N = [n for n, w in enumerate(ways) if w.get("oneway") and not w.get("ring") and not w.get("dual") and not w["cls"].endswith("_link") and w["cls"] in MAIN + ("unclassified", "residential") and len(w["P"]) > 2]
    if len(N) < 2:
        return z
    P = np.vstack([np.asarray(ways[n]["P"], float) for n in N])
    T = np.vstack([np.gradient(np.asarray(ways[n]["P"], float), axis=0) for n in N])
    T /= np.maximum(np.hypot(*T.T), 1e-9)[:, None]
    I = np.concatenate([np.arange(off[n], off[n + 1]) for n in N])
    W = np.concatenate([np.full(len(ways[n]["P"]), ways[n]["w"] / 2) for n in N])
    K = np.concatenate([np.full(len(ways[n]["P"]), k) for k, n in enumerate(N)])
    nm = [ways[n].get("ref") or ways[n].get("name") or "" for n in N]
    c = 20.0
    G = {}
    for k, (a, b) in enumerate(P):
        G.setdefault((int(a // c), int(b // c)), []).append(k)
    d = np.zeros(len(P))
    hit = np.zeros(len(P), bool)
    for k, (a, b) in enumerate(P):
        if not nm[K[k]]:
            continue
        q = np.array([j for u in (-1, 0, 1) for v in (-1, 0, 1) for j in G.get((int(a // c) + u, int(b // c) + v), ()) if K[j] != K[k] and nm[K[j]] == nm[K[k]]])
        if not len(q):
            continue
        q = q[(T[q] @ T[k]) < -0.8]
        e = P[q] - P[k]
        q = q[np.abs(e @ T[k]) < 3.0] if len(q) else q
        if not len(q):
            continue
        g = np.hypot(*(P[q] - P[k]).T)
        j = q[int(g.argmin())]
        if 1.0 < g.min() < W[k] + W[j] + 1.5:                # (their asphalt meets)
            d[k], hit[k] = 0.5 * (z[I[j]] - z[I[k]]), True
    if not hit.any():
        return z
    z = z.copy()
    big = 0.0
    for k, n in enumerate(N):
        m = K == k
        if not hit[m].any():
            continue
        s = _arc(ways[n]["P"])
        h, y = hit[m], d[m]
        w = np.exp(-0.5 * ((s[:, None] - s[None]) / 12.0) ** 2) if len(s) < 1500 else None
        if w is not None:                                    # past the end of the pair the difference fades out over some 30 m
            y = np.where(h, y, (w @ (y * h)) / np.maximum(w.sum(1), 1e-9))
        y = np.where(fixed[I[m]], 0.0, y)
        big = max(big, float(np.abs(y).max()))
        z[I[m]] += y
    log("main roads: twin one-way lines brought to one height on %.1f km, moved by up to %.2f m" % (hit.sum() * 3.0 / 1000, big))
    return z


def heights(S, mask, z, zfun, near_loop'''),
('''    mask, z = np.array(mask, bool), np.array(z, float)
    zc = ''','''    mask, z = np.array(mask, bool), np.array(z, float)
    fixed0 = mask.copy()
    zc = '''),
('''    log("main roads: %d height lines over whole roads''','''    z = np.where(mask, _twins(ways, off, np.where(mask, z, zc), fixed0, log), z)
    log("main roads: %d height lines over whole roads''')])
