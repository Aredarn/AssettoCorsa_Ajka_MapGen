def edit(f,pairs):
    s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
    for a,b in pairs:
        a,b=a.replace("\n",nl),b.replace("\n",nl); assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
edit("road_heights.py",[('''            out[k] = Q[j, 2] * (1 - t[j]) + Q[j + 1, 2] * t[j]
            ok[k] = 1.0
''','''            out[k] = Q[j, 2] * (1 - t[j]) + Q[j + 1, 2] * t[j]
            ok[k] = 1.0 if min(Q[j, 3], Q[j + 1, 3]) > 0.5 else 0.5      # 1: photos measured it, 0.5: a known road, no photos here
'''),
('''        if not np.abs(dz).max() > 0.5:
            continue
        nm = lambda''','''        if not (ok & ~bad).any():
            continue
        known = np.convolve((ok & ~bad).astype(float), np.ones(5) / 5, "same") > 0.5 if len(ok) > 5 else ok & ~bad
        nm = lambda'''),
('''            if np.abs(v).max() > 0.02:
                ways[i] = np.c_[U, v].round(2).tolist()
''','''            if np.abs(v).max() > 0.02 or known[j].any():
                ways[i] = np.c_[U, v, known[j]].round(2).tolist()
'''),
('''lie above (or below)''','''lie above (or below)''')][:3])
edit("mainroads.py",[('''                m_ = k_ > 0
                dz[i0:i1][m_], known[i0:i1][m_] = v[m_], True
''','''                m_ = k_ > 0
                dz[i0:i1][m_], known[i0:i1][m_] = v[m_], k_[m_] > 0.75
'''),
('''        hit, top = _dips(g, d, br, keepout, {5: 0.045, 4: 0.045, 3: 0.06, 2: 0.10}[rk])
''','''        hit, top = _dips(g, d, br, keepout | known, {5: 0.045, 4: 0.045, 3: 0.06, 2: 0.10}[rk])      # (v103: what the photos measured is no dip of the model)
        hit &= ~known
''')])
