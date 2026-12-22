s=open("dual.py",encoding="utf-8").read()
old_start = s.index('        near = np.zeros(len(s), bool)\n        d = [np.hypot(*(A - p).T).min()')
old_end = s.index('        k = 0\n        while k < len(s):\n            if not near[k]:')
new='''        d = [np.hypot(*(A - p).T).min() if len(A) else 1e9 for p in C]
        sep = np.interp(s, c["L"], c["sep"])
        gap = sep - W
        ok = (np.array(d) < 12.0)
        ok &= np.array([min([1e9] + [float(np.hypot(*(np.asarray(k["P"]) - p).T).min()) for k in S.get("decks") or ()]) > 14.0 for p in C])
        near = ok & (gap > 1.4)
        nrm = _pos(c, s, np.ones(len(s))) - C
        z = np.interp(s, c["L"], c["z"]) - base
        # v101: where the two carriageways part (the median still narrow and widening, or paved: the hatched nose at
        # road 8's start east of Ajka, Street View 2026) a concrete barrier, the W-beam only on the full-width median;
        # not where a street crosses or meets the median
        paved = np.array([B.sidx.edge_dist(float(p[0]), float(p[1])) <= 0.5 for p in C]) if getattr(B, "sidx", None) \\
            else np.zeros(len(s), bool)
        taper = np.abs(np.gradient(sep, s)) > 0.004 if len(s) > 1 else np.zeros(len(s), bool)
        tap = ok & (gap > 0.7) & (paved | taper)
        if tap.any() and len(others):
            tap &= np.array([np.hypot(*(others - p).T).min() > 15.0 for p in C])
        n_j += _runs(tap, lambda q: _jersey(B, C[q], nrm[q], z[q]), min_len=12.0)
        near &= ~paved & ~tap
'''
s = s[:old_start] + new + s[old_end:]
open("dual.py","w",encoding="utf-8").write(s); print("ok")
