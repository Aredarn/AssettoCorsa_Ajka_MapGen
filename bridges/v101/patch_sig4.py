f="town_extras.py"; s=open(f,encoding="utf8").read()
old='''    zg = B.ground(x, y)
    yaw = math.atan2(face[1], face[0]) + math.pi / 2
    B.g.box("det_metal", (x, y, zg - 0.3), (0.12, 0.12, 3.9), uv_full=True)
    B.g.box("det_signback", (x, y, zg + 2.55), (0.32, 0.3, 0.95), yaw=yaw, uv_full=True)
    for h, mat in ((3.2, "det_red_light"), (2.9, "det_lamp"), (2.6, "det_window_lit")):
        B.g.box(mat, (x + face[0] * 0.16, y + face[1] * 0.16, zg + h), (0.2, 0.03, 0.2), yaw=yaw, uv_full=True)'''
new='''    import city as CT_                                       # (v101: the same head as the streets' junctions)
    if hasattr(B, "off_asphalt"):
        x, y = B.off_asphalt(float(x), float(y), 0.6)
    zg = B.ground(x, y)
    B.g.box("det_metal", (x, y, zg - 0.3), (0.13, 0.13, 3.75), uv_full=True)
    CT_._signal_head(B, np.array([x, y], float), zg + 2.35, np.asarray(face, float))'''
assert s.count(old)==1; s=s.replace(old,new)
open(f,"w",encoding="utf8").write(s); print("ok")
