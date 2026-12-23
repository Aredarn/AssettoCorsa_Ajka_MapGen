f="road_heights.py"; s=open(f,encoding="utf-8").read()
def rep(a,b):
    global s; assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
rep('''    if L > 700.0 and n < 6 or''','''    if n < 3 and L < 120.0:                            # (Tihany, 71122: two photo drives, 90 m, +4 m on a hillside)
        return False
    if L > 700.0 and n < 6 or''')
rep('''            out[k:j + 1] = s[k:j + 1]
        k = j + 1
''','''            # few drives: not all of it (Tihany, 7117: +3.4 m by three drives, +1.5 m by Street View's altitude)
            out[k:j + 1] = s[k:j + 1] * {2: 0.7, 3: 0.85}.get(int(np.median(cnt[k:j + 1])), 1.0)
        k = j + 1
''')
open(f,"w",encoding="utf-8").write(s); compile(s,f,"exec"); print("ok")
