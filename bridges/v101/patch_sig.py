"""v101 point 2 (the driver: "the junction with lights should be nicer and truer"): city.signals rebuilt."""
f="city.py"; s=open(f,encoding="utf8").read()
a=s.index("def _signal_head(B, p, z, face):"); b=s.index("# ------------------------------------------------------------------ roundabouts")
new='''def _disc(B, mat, c, n, r, sides=10):
    """a flat round face at c looking along n (2-D unit vector), vertical"""
    n3 = np.array([n[0], n[1], 0.0])
    s1 = np.array([-n[1], n[0], 0.0])
    s2 = np.array([0.0, 0.0, 1.0])
    ang = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    V = [tuple(c)] + [tuple(np.asarray(c) + r * (math.cos(a) * s1 + math.sin(a) * s2)) for a in ang]
    F = [[0, 1 + (k + 1) % sides, 1 + k] for k in range(sides)]
    if np.dot(np.cross(np.array(V[1]) - V[0], np.array(V[2]) - V[0]), n3) < 0:
        F = [[f_[0], f_[2], f_[1]] for f_ in F]
    B.g.add(mat, np.array(V, float), F, np.zeros((len(V), 2)))


def _signal_head(B, p, z, face, lamps=("det_red_light", "det_lamp", "det_green_light"), plate=True):
    """a signal head with its bottom at z: dark housing, a black back plate (the big roads), round lamps with visors"""
    f = np.asarray(face, float)
    f = f / max(float(np.hypot(*f)), 1e-9)
    yaw = math.atan2(f[1], f[0]) + math.pi / 2
    n = len(lamps)
    hh = 0.32 * n + 0.06
    B.g.box("det_signback", (p[0], p[1], z), (0.3, 0.24, hh), yaw=yaw, uv_full=True)
    if plate:
        q = np.asarray(p) - f * 0.13
        B.g.box("det_signback", (q[0], q[1], z - 0.1), (0.56, 0.03, hh + 0.2), yaw=yaw, uv_full=True)
    for k, mat in enumerate(lamps):
        zc = z + hh - 0.19 - 0.32 * k
        q = np.asarray(p) + f * 0.125
        _disc(B, mat, (q[0], q[1], zc), f, 0.1)
        v0, v1 = np.asarray(p) + f * 0.12, np.asarray(p) + f * 0.3
        B.g.tube("det_signback", [(v0[0], v0[1], zc + 0.02), (v1[0], v1[1], zc + 0.06)], 0.12, sides=8)


def _post_at(B, q, clear=0.6):
    """a post's foot: off every road surface (loop, streets); None where there is no room"""
    if hasattr(B, "off_asphalt"):
        q = np.array(B.off_asphalt(float(q[0]), float(q[1]), clear))
    return _off_net(B, q)


def signals(B, X, nodes):
    """every OSM signalled junction on the streets, per approach: a stop line, a zebra between it and the junction, a
    signal post on the right just behind the stop line (its foot off the asphalt), on the wide and main roads a mast arm
    with a head over the lanes and a second post on the left; at both ends of the zebra a pedestrian signal looking
    across. v101: one post per place (the mast pole was a second box in the first), round lamps with visors and back
    plates, posts kept off every street's asphalt, nothing built twice where two approaches share a corner."""
    S = B.S
    n_app = n_post = n_ped = 0
    import junctions as JN
    if S.get("net") is None:
        S["signal_pts"] = [(float(a), float(b)) for a, b in nodes]
    apps = JN.signal_approaches(S)
    posts = []

    def free(q, r=1.6):
        return all(math.hypot(q[0] - a, q[1] - b) > r for a, b in posts)
    for ap in apps:
        n, m, pm, t_in = ap["n"], ap["m"], ap["pm"], ap["t_in"]
        w = S["ways"][n]
        right = np.array([t_in[1], -t_in[0]])
        half = w["w"] / 2
        z = X.zf(int(X.off[n]) + m)
        _bar(B, pm, t_in, -0.25, 0.25, -(half - 0.2), 0.0, z)            # stop line, incoming lane
        u = -half + 0.45                                                    # zebra, whole width
        while u + 0.5 <= half - 0.35:
            _bar(B, pm, t_in, 1.0, 5.0, u, u + 0.5, z)
            u += 1.0
        main = w["prio"] >= 5 or half >= 4.5
        post = _post_at(B, pm + right * (half + 0.9) - t_in * 0.3)
        if post is not None and free(post):
            zg = B.ground(float(post[0]), float(post[1]))
            posts.append((float(post[0]), float(post[1])))
            n_post += 1
            if main:                                                        # mast arm: one 6.3 m pole, arm over the lanes
                B.g.box("det_metal", (post[0], post[1], zg - 0.3), (0.2, 0.2, 6.6), uv_full=True)
                arm_end = pm - right * (half * 0.35)
                v = arm_end - post
                L = float(np.linalg.norm(v))
                if L > 0.5:
                    mid = (post + arm_end) / 2
                    B.g.box("det_metal", (mid[0], mid[1], zg + 5.85), (L, 0.12, 0.12), yaw=math.atan2(v[1], v[0]), uv_full=True)
                    _signal_head(B, arm_end, zg + 4.75, -t_in)
            else:
                B.g.box("det_metal", (post[0], post[1], zg - 0.3), (0.13, 0.13, 3.75), uv_full=True)
            _signal_head(B, post, zg + 2.35, -t_in, plate=main)
        if main:                                                            # the left post (a repeater by the median / far kerb)
            q = _post_at(B, pm - right * (half + 0.9) - t_in * 0.3) if w.get("oneway") else None
            if q is not None and free(q):
                zg = B.ground(float(q[0]), float(q[1]))
                posts.append((float(q[0]), float(q[1])))
                B.g.box("det_metal", (q[0], q[1], zg - 0.3), (0.13, 0.13, 3.75), uv_full=True)
                _signal_head(B, q, zg + 2.35, -t_in, plate=True)
                n_post += 1
        for sd in (1.0, -1.0):                                              # pedestrian signals at the zebra ends
            q = _post_at(B, pm + t_in * 3.0 + right * sd * (half + 0.7))
            if q is None or not free(q, 1.2):
                continue
            zg = B.ground(float(q[0]), float(q[1]))
            posts.append((float(q[0]), float(q[1])))
            B.g.box("det_metal", (q[0], q[1], zg - 0.3), (0.1, 0.1, 2.75), uv_full=True)
            _signal_head(B, q, zg + 1.75, -right * sd, lamps=("det_red_light", "det_green_light"), plate=False)
            n_ped += 1
        n_app += 1
    B.notes["signal_junctions"] = len({ap["node"] for ap in apps})
    B.notes["signal_approaches"] = n_app
    B.notes["signal_posts"] = n_post
    B.notes["signal_pedestrian_heads"] = n_ped
    B.signal_posts = posts


'''
s=s[:a]+new+s[b:]
open(f,"w",encoding="utf8").write(s); print("ok")
