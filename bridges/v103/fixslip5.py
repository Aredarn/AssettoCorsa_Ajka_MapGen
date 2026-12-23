p='mainroads.py'; s=open(p,encoding='utf8').read()
a='''            if mask[off[n] + k] and np.isnan(cor[k]):
                e = np.hypot(*(PA - P[k]).T)
                e[own] = 1e9
                e[mask] = 1e9
                j = int(e.argmin())
                if e[j] < 2.5 and abs(zc[j] - zc[off[n] + k]) < most_main:
                    cor[k] = zc[j] - zc[off[n] + k]
'''; assert s.count(a)==1
s=s.replace(a,'''            if mask[off[n] + k] and np.isnan(cor[k]):
                e = np.hypot(*(PA - P[k]).T)
                e[own] = 1e9
                q = np.nonzero(e < 2.5)[0]
                q = q[np.argsort(e[q], kind="stable")]
                q = q[np.unique(WI[q], return_index=True)[1]]  # (the nearest sample of each other road there: two that run on as each other outvote one)
                if len(q):
                    v = float(np.median(np.r_[zw[q], zc[off[n] + k]] if len(q) == 2 else zw[q]))
                    if abs(v - zc[off[n] + k]) < most_main:
                        cor[k] = v - zc[off[n] + k]
''')
a='''        mask[own] |= put
'''; assert s.count(a)==1
s=s.replace(a,a+'''        zw[own] = np.where(put, z[own], zw[own])
''')
a='''    PA = np.vstack([np.asarray(w["P"], float) for w in ways])
'''; assert s.count(a)==1
s=s.replace(a,a+'''    WI = np.repeat(np.arange(len(ways)), [len(w["P"]) for w in ways])
    zw = zc.copy()                                             # (heights as corrected so far)
''')
open(p,'w',encoding='utf8',newline='').write(s)
