import ast
f = "detail_build.py"; s = open(f, encoding="utf-8").read()
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:80]); s = s.replace(a, b)
rep('''        L = np.r_[0, np.cumsum(np.hypot(*np.diff(pts[:, :2], axis=0).T))]
        # beam: two faces (front towards the road, back away), sampled every sample
        for k in range(len(pts) - 1):
            a, b = pts[k], pts[k + 1]
''', '''        L = np.r_[0, np.cumsum(np.hypot(*np.diff(pts[:, :2], axis=0).T))]
        # v101: open where a street's asphalt joins at the same height (a rail stood across a slip road's lane)
        mouth = np.zeros(len(pts), bool)
        if self.S is not None and self.S.get("net") is not None:
            import roadnet as NET_
            mouth = np.asarray(NET_.field_at(self.S, pts[:, :2])) < 0.15
            q_ = np.nonzero(mouth)[0]
            if len(q_):
                mouth[q_] = np.abs(np.asarray(NET_.surface(self.S, pts[q_, :2])) - float(self.c.get("base", 0.0)) - pts[q_, 2]) < 1.5
        # beam: two faces (front towards the road, back away), sampled every sample
        for k in range(len(pts) - 1):
            if mouth[k] or mouth[k + 1]:
                continue
            a, b = pts[k], pts[k + 1]
''')
rep('''            p = pts[j]
            i = idx[j]
            off = side * 0.12
''', '''            if mouth[j]:
                continue
            p = pts[j]
            i = idx[j]
            off = side * 0.12
''')
rep('''                        for nb_ in (1, -1, 2 ** 21, -2 ** 21):''', '''                        for nb_ in (1, -1, 2 ** 21, -2 ** 21) if mat.startswith("det_metal") else ():''')
ast.parse(s); open(f, "w", encoding="utf-8", newline="\n").write(s); print("ok")
