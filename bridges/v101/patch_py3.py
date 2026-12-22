s=open("plant_yard.py",encoding="utf-8").read()
old='''            Q = _clip(P, gx, gy, gx + cell, gy + cell)
            if len(Q) < 3:
                continue
            Z = [(q[0], q[1], B.ground(float(q[0]), float(q[1])) + dz) for q in Q]
            for k in range(1, len(Z) - 1):
                tri = (Z[0], Z[k], Z[k + 1])
                B.g.tri(mat, *tri, tuple((p[0] / tile, p[1] / tile) for p in tri))
                n += 1'''
new='''            Q = _clip(P, gx, gy, gx + cell, gy + cell)
            # (a corner of the outline on a cell line gives the same point twice: no zero-area triangles - Blender's
            # normals crashed on them)
            Q = [q for i, q in enumerate(Q) if math.hypot(q[0] - Q[i - 1][0], q[1] - Q[i - 1][1]) > 1e-3]
            if len(Q) < 3:
                continue
            Z = [(q[0], q[1], B.ground(float(q[0]), float(q[1])) + dz) for q in Q]
            for k in range(1, len(Z) - 1):
                tri = (Z[0], Z[k], Z[k + 1])
                ar = 0.5 * abs((tri[1][0] - tri[0][0]) * (tri[2][1] - tri[0][1]) - (tri[2][0] - tri[0][0]) * (tri[1][1] - tri[0][1]))
                if ar < 0.01:
                    continue
                B.g.tri(mat, *tri, tuple((p[0] / tile, p[1] / tile) for p in tri))
                n += 1'''
assert s.count(old)==1; s=s.replace(old,new)
open("plant_yard.py","w",encoding="utf-8").write(s); print("ok")
