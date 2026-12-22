import ast
f="bridges/v101/offroad.py"; s=open(f,encoding="utf-8").read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
r('''the other
               small pieces of the same post (their middle within 0.7 m of it);''','''the other
               small pieces that touch it (the post of a sign, the pole of a lamp's arm);''')
r('"det_glass", "det_xing")','"det_glass", "det_xing", "det_rs", "det_beacon")')
r('anchor[k].append((*(lo + hi)[:2] / 2, lo[2], hi[2]))','anchor[k].append((lo, hi))')
i=s.index("    # the rest of the same post, and whole things"); j=s.index('    tmp = out + ".off.tmp"')
s=s[:i]+'''    # the rest of the same post, and whole things: every small piece round the spot first, then those that touch what has gone
    P = [[] for _ in S]
    for i in N:
        h = L[i][3][2]; mt = mats[h[7]]
        if not mt.startswith(ANY) or not h[6] or not len(S): continue
        near = np.nonzero(np.hypot(Q[:, 0] - h[11], Q[:, 1] + h[13]) < h[14] + np.array([s[2] for s in S]) + 4)[0]
        X = None
        for k in near:
            s = S[k]
            if s[3] == "cut" or (s[3] == "post" and (not anchor[k] or not mt.startswith(SMALL))): continue
            if X is None: X, F = geo(i); c = X[F].mean(1); lb = None
            w = np.hypot(*(c[:, :2] - Q[k]).T) < s[2] + 4
            if not w.any(): continue
            if lb is None: lb = comps(X, F)
            for l in np.unique(lb[w]):
                tt = np.nonzero(lb == l)[0]; p = X[F[tt]].reshape(-1, 3); lo, hi = p.min(0), p.max(0); size = np.hypot(*(hi - lo)[:2])
                if s[3] == "all":
                    if np.hypot(*((lo + hi)[:2] / 2 - Q[k])) < s[2] and size < 2 * s[2] + 1: cut(i, tt, k, X, F)
                elif size <= 3.5: P[k].append((i, tt, lo, hi))
    for k in range(len(S)):
        grow = True
        while grow:
            grow = False
            for q in list(P[k]):
                if any((q[2] < b + 0.12).all() and (q[3] > a - 0.12).all() for a, b in anchor[k]):
                    X, F = geo(q[0]); cut(q[0], q[1], k, X, F); anchor[k].append((q[2], q[3])); P[k].remove(q) if False else None; P[k] = [z for z in P[k] if z is not q]; grow = True
'''+s[j:]
s=s.replace("anchor[k].append((q[2], q[3])); P[k].remove(q) if False else None; P[k] =","anchor[k].append((q[2], q[3])); P[k] =")
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
