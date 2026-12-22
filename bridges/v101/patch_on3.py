s = open("bridges/v101/onroad.py", encoding="utf-8").read()
def r(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)
r('''    K, Z, SK = K[keep], Z[keep], SK[keep]; coarse''', '''    deep = keep.copy()                                         # (1 m and more in from the edge)
    ki = np.nonzero(keep)[0]; kk, zz = K[ki], Z[ki]; Kk, Zk, SKk = K[ki], Z[ki], SK[ki]; SKall = SK; SK = SKk; dk = np.ones(len(ki), bool)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ok, z2 = at(Kk, Zk, (gx[ki] + dx) * 2 ** 18 + gy[ki] + dy, zz, 0.25); dk &= ok & (np.abs(z2 - zz) < 0.25)
    K, Z, DEEP = Kk, Zk, dk; coarse''')
r('''k = key(np.floor(P[:, 0] / C).astype(np.int64), np.floor(P[:, 1] / C).astype(np.int64)); ok, zr = at(K, Z, k, P[:, 2], 0.0)
''', '''k = key(np.floor(P[:, 0] / C).astype(np.int64), np.floor(P[:, 1] / C).astype(np.int64)); ok, zr, dp = at(K, Z, k, P[:, 2], 0.0, DEEP)
''')
r('''def at(K, Z, k, z, up):''', '''def at(K, Z, k, z, up, D=None):''')
r('''    return ok, Z[full]
''', '''    return (ok, Z[full]) if D is None else (ok, Z[full], D[full])
''')
r('''np.c_[P[q], dz[q]], kind(mt)''', '''np.c_[P[q], dz[q], dp[q]], kind(mt)''')
r('''            L.append((cells, "  %-26s (%.1f, %.1f) %5.1f x %5.1f m  %6.2f m2  %.2f..%.2f m up  %s" % (kd[2:], *p[:, :2].mean(0), *(hi - lo), cells, p[:, 3].min(), p[:, 3].max(), ", ".join(m))))
''', '''            isdeep = bool(p[:, 4].any()); nd += isdeep
            L.append((cells, "  %-26s (%.1f, %.1f) %5.1f x %5.1f m  %6.2f m2  %.2f..%.2f m up  %s  %s" % (kd[2:], *p[:, :2].mean(0), *(hi - lo), cells, p[:, 3].min(), p[:, 3].max(), "IN THE LANE" if isdeep else "at the edge", ", ".join(m))))
''')
r('''        L = []
        for a, b in zip(cut[:-1]''', '''        L = []; nd = 0
        for a, b in zip(cut[:-1]''')
r('''tot[kd] += len(L); lines.append("== %s  %s: %d spots, %.0f m2" % (f.replace("\\\\", "/").split("/")[-1], kd[2:], len(L), sum(a for a, _ in L)))''',
  '''tot[kd] += nd; edge[kd] += len(L) - nd; lines.append("== %s  %s: %d spots, %.0f m2; %d of them 1 m or more in from the edge" % (f.replace("\\\\", "/").split("/")[-1], kd[2:], len(L), sum(a for a, _ in L), nd))''')
r('''tot = collections.Counter(); lines''', '''tot = collections.Counter(); edge = collections.Counter(); lines''')
r('''print("ON ROAD: %d spots of kerbs, islands, pavements, poles, signs, barriers, houses" % hard)''',
  '''print("ON ROAD: %d spots of kerbs, islands, pavements, poles, signs, barriers, houses in a lane, %d more touch the outer metre" % (hard, sum(v for k, v in edge.items() if k[0] in HARD)))''')
open("bridges/v101/onroad.py", "w", encoding="utf-8", newline="\n").write(s)
