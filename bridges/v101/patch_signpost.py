s=open("city.py",encoding="utf-8").read()
old='''    zg = B.ground(float(p[0]), float(p[1]))
    if post:
        B.g.box("det_metal", (p[0], p[1], zg - 0.3), (0.07, 0.07, h_top + 0.3), uv_full=True)
    f = np.asarray(face, float)
    f = f / max(np.linalg.norm(f), 1e-9)
    r = np.array([-f[1], f[0]])
    c = np.asarray(p, float) + f * 0.05
    z = zg + h_top
    for mat in faces:
'''
new='''    f = np.asarray(face, float)
    f = f / max(np.linalg.norm(f), 1e-9)
    # v101: two signs a hand apart (two Mapillary detections of one post, a yield sign by a crossing sign) share one
    # post: the second's boards go under the first's, or on its back when they face the other way
    reg = B.__dict__.setdefault("_sign_posts", {})
    key = (int(math.floor(p[0] / 2.0)), int(math.floor(p[1] / 2.0)))
    old_ = None
    if post:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for e in reg.get((key[0] + dx, key[1] + dy), ()):
                    if np.hypot(e["p"][0] - p[0], e["p"][1] - p[1]) < 1.0 and (old_ is None or
                            np.hypot(e["p"][0] - p[0], e["p"][1] - p[1]) < np.hypot(old_["p"][0] - p[0], old_["p"][1] - p[1])):
                        old_ = e
    if old_ is not None:
        p, zg = old_["p"], old_["zg"]
        n_b = len(faces)
        if float(np.dot(f, old_["f"])) <= -0.5 and old_["back"] is None:
            h_top = old_["top"]                            # back to back, at the same height
            old_["back"] = h_top - n_b * (size + 0.08)
        else:
            low = min(old_["low"], old_["back"] if old_["back"] is not None else 1e9)
            h_top = low - 0.06
            if h_top - n_b * (size + 0.08) < 0.9:          # no room under it: on top, the post a little longer
                h_top = old_["top"] + n_b * (size + 0.08)
                B.g.box("det_metal", (p[0], p[1], zg + old_["top"] - 0.05), (0.07, 0.07, h_top - old_["top"] + 0.05), uv_full=True)
                old_["top"] = h_top
            else:
                old_["low"] = h_top - n_b * (size + 0.08)
        B.notes["signs_on_a_shared_post"] = B.notes.get("signs_on_a_shared_post", 0) + 1
    else:
        zg = B.ground(float(p[0]), float(p[1]))
        if post:
            B.g.box("det_metal", (p[0], p[1], zg - 0.3), (0.07, 0.07, h_top + 0.3), uv_full=True)
            reg.setdefault(key, []).append(dict(p=np.asarray(p, float).copy(), zg=zg, f=f, top=h_top,
                                                low=h_top - len(faces) * (size + 0.08), back=None))
    r = np.array([-f[1], f[0]])
    c = np.asarray(p, float) + f * 0.05
    z = zg + h_top
    for mat in faces:
'''
assert s.count(old)==1; s=s.replace(old,new)
open("city.py","w",encoding="utf-8").write(s); print("ok")
