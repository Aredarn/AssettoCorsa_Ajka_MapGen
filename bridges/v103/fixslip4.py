p='mainroads.py'; s=open(p,encoding='utf8').read()
a='''        for k, p in enumerate(P):
            if mask[off[n] + k]:
                continue
            t = np.clip('''; assert s.count(a)==1
s=s.replace(a,'''        cor = np.full(len(P), np.nan)                          # metres to the height it should have, where known
        for k, p in enumerate(P):
            t = np.clip(''')
a='''            j = int(np.where(ok, q - 100.0 * rg_, 1e9).argmin())
            g = int(not rg_[j])
            mask[off[n] + k], z[off[n] + k] = True, zz[j]
            cnt[g] += 1
            if abs(zz[j] - zc[off[n] + k]) > big[g]:
                big[g], at[g] = abs(zz[j] - zc[off[n] + k]), p
'''; assert s.count(a)==1
s=s.replace(a,'''            j = int(np.where(ok, q - 100.0 * rg_, 1e9).argmin())
            g = int(not rg_[j])
            cor[k] = zz[j] - zc[off[n] + k]
            cnt[g] += 1
            if abs(cor[k]) > big[g]:
                big[g], at[g] = abs(cor[k]), p
        # a bridge's ramp lifts the slip roads that end on it by the same metres as itself, end to end: one that lay 1.2 m off before lies so after it, and its
        # far end hangs over a road that was not lifted
        own = slice(off[n], off[n + 1])
        for k in (0, len(P) - 1):
            if mask[off[n] + k] and np.isnan(cor[k]):
                e = np.hypot(*(PA - P[k]).T)
                e[own] = 1e9
                e[mask] = 1e9
                j = int(e.argmin())
                if e[j] < 2.5 and abs(zc[j] - zc[off[n] + k]) < most_main:
                    cor[k] = zc[j] - zc[off[n] + k]
        kn = np.nonzero(np.isfinite(cor))[0]
        if not len(kn):
            continue
        sl = _arc(P)
        dn = np.abs(sl[:, None] - sl[kn][None])
        jn = dn.argmin(1)
        f = np.clip(1.0 - dn.min(1) / 40.0, 0.0, 1.0)
        c_ = np.where(np.isfinite(cor), cor, cor[kn][jn] * f * f * (3.0 - 2.0 * f))
        put = np.isfinite(cor) | mask[own]                     # (what the ramp pinned follows, fading out over 40 m; the rest is free)
        z[own] = np.where(put, zc[own] + c_, z[own])
        mask[own] |= put
''')
a='''    cnt, big, at = [0, 0], [0.0, 0.0], [None, None]
'''; assert s.count(a)==1
s=s.replace(a,a+'''    PA = np.vstack([np.asarray(w["P"], float) for w in ways])
''')
open(p,'w',encoding='utf8',newline='').write(s)
