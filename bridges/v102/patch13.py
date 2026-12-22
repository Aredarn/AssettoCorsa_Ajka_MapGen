import ast
f="bridges/v102/groundskin.py"; s=open(f,encoding="utf-8").read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:90]); s=s.replace(a,b)
r("        for q in (8, 4, 2):                                     # cells to a side: 16, 8, 4 m\n","        for q in (32, 16, 8, 4, 2):                             # cells to a side: 64, 32, 16, 8, 4 m\n")
i=s.index("            if q > 2:                                          # flat enough"); j=s.index("            for yy, xx, hh in zip(y[ok], x[ok], h[ok]):")
s=s[:i]+'''            if q > 2 and ok.any():                             # flat enough: nowhere more than FLAT off the square's own plane
                k_ = np.nonzero(ok)[0]; u = np.arange(q + 1) / q; dev = np.zeros(len(k_))
                for a_ in range(q + 1):
                    for b_ in range(q + 1):
                        d_ = np.abs(H[y[k_] + a_, x[k_] + b_] - ((h[k_, 0] * (1 - u[b_]) + h[k_, 1] * u[b_]) * (1 - u[a_]) + (h[k_, 3] * (1 - u[b_]) + h[k_, 2] * u[b_]) * u[a_])); dev = np.maximum(dev, np.where(np.isfinite(d_), d_, 9.0))
                ok[k_] = dev < FLAT
'''+s[j:]
r("C, REACH, TILE, PAD = 2.0, 60.0, 2048.0, 96.0\n","C, REACH, TILE, PAD = 2.0, 60.0, 2048.0, 96.0\nFLAT = 0.25          # m\nBOX = [float(v) for v in os.environ['SKINBOX'].split(',')] if os.environ.get('SKINBOX') else None      # (tests: only tiles that touch x0,y0,x1,y1)\n")
r("    for tn, (a, b) in enumerate(sorted(tiles)):\n","    if BOX: tiles = {(a, b) for a, b in tiles if a * TILE < BOX[2] and (a + 1) * TILE > BOX[0] and b * TILE < BOX[3] and (b + 1) * TILE > BOX[1]}\n    for tn, (a, b) in enumerate(sorted(tiles)):\n")
r("nt += len(l) // 3","nt += l.size // 3")
r("4 m squares, joined to 8 and 16 m where flat.","4 m squares, joined to 8, 16, 32 and 64 m where they are flat to 0.25 m.")
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
