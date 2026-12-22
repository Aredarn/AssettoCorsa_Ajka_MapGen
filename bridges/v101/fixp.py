s=open("bridges/v101/patch_onroad.py",encoding="utf-8").read()
A='''def rep(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:90])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8", newline="\\n").write(s)
'''
assert s.count(A)==1
s=s.replace(A,'''def rep(f, pairs, after=None):
    s = open(f, encoding="utf-8").read()
    head = ""
    if after:
        i = s.index(after); head, s = s[:i], s[i:]
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:90])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8", newline="\\n").write(head + s)
''')
a='''(-0.3 if low else 0.1) - zq), yaw=yaw, tile=3.0, group="phys")
\'\'\')])'''
assert s.count(a)==1
s=s.replace(a,a[:-1]+', after="def build(B, S, rail=None):")')
open("bridges/v101/patch_onroad.py","w",encoding="utf-8").write(s)
