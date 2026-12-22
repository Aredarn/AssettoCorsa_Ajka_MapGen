import ast
f="bridges/v101/offroad.py"; s=open(f,encoding="utf-8").read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
r('''       "all":  every piece''','''       "piece": like post, for one bigger thing (up to 12 m, a solar panel): only the pieces found in the lane;
       "shrink", f: the piece found in the lane (a mast's foundation slab) made smaller round its own middle, f times;
       "move", dx, dy: every piece inside the square of +-radius goes dx, dy metres further (the hospital's helipad);
       "all":  every piece''')
r('Nothing else changes: other meshes byte for byte, vertices stay, only index lists get shorter.','Nothing else changes: other meshes byte for byte.')
r('"det_rs", "det_beacon")','"det_rs", "det_beacon", "det_stone")')
r('"det_door", "det_window")','"det_door", "det_window", "det_car", "det_lm_helipad")')
r('''            if s[3] == "cut": cut(i, t[q], k, X, F); continue
''','''            if s[3] == "cut":
                if kindof(mt): cut(i, t[q], k, X, F)
                continue
            if s[3] in ("move", "all"): continue
            if s[3] in ("piece", "shrink"):
                if not mt.startswith(ANY): continue
                if lb is None: lb = comps(X, F)
                for l in np.unique(lb[t[q]]):
                    tt = np.nonzero(lb == l)[0]; p = X[F[tt]].reshape(-1, 3); lo, hi = p.min(0), p.max(0)
                    if np.hypot(*(hi - lo)[:2]) > (12 if s[3] == "piece" else 20): continue
                    if s[3] == "piece": cut(i, tt, k, X, F)
                    else: shift(i, F[tt], k, ((lo + hi) / 2)[:2], s[5], (0, 0), hi - lo)
                continue
''')
r('''    # the pieces found in the lane
''','''    vmod = {}
    def kindof(mt): return mt.startswith(("det_metal", "det_wood", "det_fence", "det_kerb", "det_paver", "det_concrete"))
    def shift(i, F_, k, c, fac, d, size):
        w = vmod.setdefault(i, {}); u = [q for q in np.unique(F_).tolist() if q not in w]
        for q in u: w[q] = (c, fac, d)
        if u: note[k].append("%s %d corners of a piece %.1f x %.1f m" % (mats[L[i][3][2][7]], len(u), *size[:2]))
    # the pieces found in the lane
''')
r('''if s[3] in ("cut", "curb") or (s[3]''','''if s[3] in ("cut", "curb", "piece", "shrink") or (s[3]''')
r('''                if s[3] == "all":
                    if''','''                if s[3] == "move":
                    if (np.abs(lo[:2] - Q[k]) < s[2]).all() and (np.abs(hi[:2] - Q[k]) < s[2]).all() and mt.startswith(("det_concrete", "det_lm_helipad")): shift(i, F[tt], k, (0, 0), 1.0, s[5:7], hi - lo)
                elif s[3] == "all":
                    if''')
i=s.index("        for i in sorted(drop):"); j=s.index("        upto(len(m)); o.seek(kc)")
s=s[:i]+'''        for i in sorted(set(drop) | set(vmod)):
            s, e, nm, d = L[i]; vo, io, h = d; F = np.ndarray((h[6], 3), "<u2", m, io); k = np.ones(h[6], bool); k[list(drop.get(i, ()))] = False; n += (~k).sum()
            if not k.any(): upto(s); a = e; gone += 1; continue
            tail = bytearray(m[io + h[6] * 6:e])
            if i in vmod:
                A = np.ndarray((h[5], 11), "<f4", m, vo).copy()
                for q, (c, fac, dd) in vmod[i].items():                     # (AC axes: x, height, -y)
                    A[q, 0] = c[0] + (A[q, 0] - c[0]) * fac + dd[0]; A[q, 2] = -(c[1] + (-A[q, 2] - c[1]) * fac + dd[1])
                upto(vo); o.write(A.tobytes()); a = io - 4
                lo, hi = A[:, :3].min(0), A[:, :3].max(0); c = (lo + hi) / 2; struct.pack_into("<4f", tail, 16, *map(float, c), float(np.sqrt(((A[:, :3] - c) ** 2).sum(1).max())) * 1.0001)
            upto(io - 4); o.write(struct.pack("<I", int(k.sum()) * 3) + F[k].tobytes() + bytes(tail)); a = e
'''+s[j:]
r('L[i][2].startswith("CURB")','L[i][2].startswith("CURB")')
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
