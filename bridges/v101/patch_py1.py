s=open("plant_yard.py",encoding="utf-8").read()
old='''def fence(B, P, h=2.2, step=2.5, gap_near=None):
    """wire mesh fence on posts round the outline"""'''
new='''def fence(B, P, h=2.0, step=2.5, gap_near=None):
    """precast concrete panel fence round the outline (Street View, the plant road 2026: grey panels, posts a little
    higher)"""'''
assert s.count(old)==1; s=s.replace(old,new)
old2='''            B.g.quad("det_fence_mesh", (q0[0], q0[1], z0 + 0.05), (q1[0], q1[1], z1 + 0.05), (q1[0], q1[1], z1 + h),
                     (q0[0], q0[1], z0 + h), uv=((0, 0), (L / m / 1.6, 0), (L / m / 1.6, h / 1.4), (0, h / 1.4)), double=True)
            B.g.box("det_metal", (q0[0], q0[1], z0 - 0.3), (0.08, 0.08, h + 0.45))'''
new2='''            B.g.quad("det_concrete", (q0[0], q0[1], z0 - 0.2), (q1[0], q1[1], z1 - 0.2), (q1[0], q1[1], z1 + h),
                     (q0[0], q0[1], z0 + h), uv=((0, 0), (L / m / 2.5, 0), (L / m / 2.5, (h + 0.2) / 2.5), (0, (h + 0.2) / 2.5)), double=True)
            e = (q1 - q0) / max(float(np.hypot(*(q1 - q0))), 1e-6)
            B.g.box("det_concrete", (q0[0], q0[1], z0 - 0.3), (0.2, 0.2, h + 0.5), yaw=math.atan2(e[1], e[0]))'''
assert s.count(old2)==1; s=s.replace(old2,new2)
s=s.replace("    (from the OSM nodes); here its wire mesh fence.","    (from the OSM nodes); here its concrete panel fence (Street View).")
open("plant_yard.py","w",encoding="utf-8").write(s); print("ok")
