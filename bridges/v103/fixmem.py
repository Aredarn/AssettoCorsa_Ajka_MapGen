import re
s=open('seam_fill.py',encoding='utf-8').read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a); s=s.replace(a,b)
i=s.index('def patch('); j=s.index('def curtain('); P=s[i:j]
def rp(a,b):
    global P
    assert P.count(a)==1,(P.count(a),a); P=P.replace(a,b)
rp("_holes(N, np.union1d(kk, kf))","_holes(N, (kk, kf))")
rp("    kk, zz = _low([(ka, za), (kb, zb)])\n","    del T, far, own                                          # (v103: Veszprem's border zone filled the memory)\n    kk, zz = _low([(ka, za), (kb, zb)])\n    del ka, za, kb, zb\n")
s=s[:i]+P+s[j:]
m=re.search(r'def _has\((\w+), (\w+)\):\n(    """.*?"""\n)?',s,re.S); a,b=m.group(1),m.group(2)
s=s[:m.end()]+"    if isinstance(%s, tuple):                                 # in any of several lists (only whether, not where)\n        h = _has(%s[0], %s)[0]\n        for k in %s[1:]:\n            h = h | _has(k, %s)[0]\n        return h, None\n"%(a,a,b,a,b)+s[m.end():]
open('seam_fill.py','w',encoding='utf-8',newline='').write(s)
