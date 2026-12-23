s=open('spots.py',encoding='utf8').read()
def rep(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:70]); s=s.replace(a,b)
rep("""    def at(nm, s, lat):
        p, t = sample(P, s); p = p + np.array([-t[1], t[0]]) * lat; z = height(T, p)
""","""    def mid(s):                                              # the road's middle beside the stored line (v103 moved some lines by a metre or two)
        p, t = sample(P, s); n = np.array([-t[1], t[0]]); v = np.arange(-9, 9.01, 0.25); k = np.array([not np.isnan(height(T, p + n * q)) for q in v])
        if not k.any(): return 0.0
        i = int(np.argmin(np.where(k, np.abs(v), 99))); a = b = i
        while a > 0 and k[a - 1]: a -= 1
        while b < len(v) - 1 and k[b + 1]: b += 1
        return 0.0 if v[a] <= -2.4 and v[b] >= 2.4 else float((v[a] + v[b]) / 2)
    def at(nm, s, lat):
        p, t = sample(P, s); lat += mid(s); p = p + np.array([-t[1], t[0]]) * lat; z = height(T, p)
""")
rep("return D, bad, sample(P, g)[0]","p, t = sample(P, g); return D, bad, p + np.array([-t[1], t[0]]) * mid(g)")
open('spots.py','w',encoding='utf8',newline='\n').write(s)
