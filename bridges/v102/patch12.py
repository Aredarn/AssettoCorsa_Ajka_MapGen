import ast
f="detail_build.py"; s=open(f,encoding="utf-8").read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
r('''            if t.get("barrier") in ("fence", "wall", "hedge") and not closed:
                out["fences"].append(L)
''','''            if TC.T.get("main_roads") and t.get("wall") == "noise_barrier":
                out.setdefault("noise_walls", []).append(L)
            elif t.get("barrier") in ("fence", "wall", "hedge") and not closed:
                out["fences"].append(L)
''')
r('''    B.fences(data["fences"])
''','''    B.fences(data["fences"])
    B.noise_walls(data.get("noise_walls") or ())
''')
r('''    # ------------------------------------------------------------ side roads
    def side_roads(self, ways):
''','''    def noise_walls(self, lines):
        """v102: a mapped noise barrier (the ring road in Veszprem, 950 m): steel posts every 4 m, concrete panels 3 m high between them; open where a
        street runs through (it was a wooden paddock fence)"""
        m = 0.0
        sx = getattr(self, "sidx", None)
        for P in lines:
            P = np.asarray(P, float)
            L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            if L[-1] < 8.0:
                continue
            ts = np.linspace(0.0, L[-1], max(3, int(round(L[-1] / 4.0)) + 1))
            Q = np.c_[np.interp(ts, L, P[:, 0]), np.interp(ts, L, P[:, 1])]
            z = np.array([self.ground(a, b) for a, b in Q])
            ok = np.array([sx is None or sx.edge_dist(float(a), float(b)) > 1.5 for a, b in Q]) & (np.array([self.nearest(a, b)[1] for a, b in Q]) > self.hw + 1.5)
            top = z + 3.0
            for _ in range(2):                                     # the top edge runs smooth over the ground's small waves
                top[1:-1] = 0.25 * top[:-2] + 0.5 * top[1:-1] + 0.25 * top[2:]
            for k in range(len(Q)):
                if ok[k]:
                    self.g.box("det_metal", (Q[k, 0], Q[k, 1], z[k] - 0.4), (0.16, 0.16, top[k] - z[k] + 0.5), uv_full=True)
            for k in range(len(Q) - 1):
                if not (ok[k] and ok[k + 1]):
                    continue
                a, b = Q[k], Q[k + 1]
                w, h = float(np.hypot(*(b - a))), 3.0
                self.g.quad("det_concrete", (a[0], a[1], z[k] - 0.3), (b[0], b[1], z[k + 1] - 0.3), (b[0], b[1], top[k + 1]), (a[0], a[1], top[k]),
                            uv=((0, 0), (w / 2.7, 0), (w / 2.7, h / 2.7), (0, h / 2.7)), group="phys", double=True)
                m += w
        self.notes["noise_wall_m"] = int(m)

    # ------------------------------------------------------------ side roads
    def side_roads(self, ways):
''')
print([l for l in s.splitlines()[:60] if l.startswith(("import","from"))])
if "import trackcfg as TC" not in s: s=s.replace("import numpy as np\n","import numpy as np\n\nimport trackcfg as TC\n",1)
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
