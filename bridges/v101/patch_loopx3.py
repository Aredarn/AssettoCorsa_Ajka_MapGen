s = open("build_track.py", encoding="utf-8").read()
old = '''        S_rb["loop_decks"] = [dict(span=xs_["span"], at=xs_["at"]) for xs_ in loop_xs]    # (bridges_auto.loop_decks)'''
new = '''        S_rb["loop_decks"] = [dict(span=xs_["span"], at=xs_["at"], edge=SHOULDER_W if SHOULDER and TC.T.get("shoulder", True) else 0.0)
                              for xs_ in loop_xs]                                     # (bridges_auto.loop_decks)'''
assert s.count(old) == 1
s = s.replace(old, new)
open("build_track.py", "w", encoding="utf-8").write(s)

s = open("bridges_auto.py", encoding="utf-8").read()
old = '''def build(B, S, rail=None):'''
new = '''def loop_decks(B, S, log=print):
    """v101: the loop's own bridge spans (it crosses itself on a bridge, build_track.loop_self_bridges): the road is the
    loop's own ribbon; here the kerbs, edge beams, guardrails (collide), railings, the soffit and the abutments"""
    g = B.g
    n = 0
    hwa = np.asarray(B.hwv if B.hwv is not None else np.full(B.N, B.hw), float)
    for d in S.get("loop_decks") or ():
        idx = np.asarray(d["span"], int)
        if len(idx) < 2:
            continue
        C = np.c_[np.asarray(B.cx)[idx], np.asarray(B.cy)[idx]]
        zs = np.asarray(B.cz, float)[idx]
        hw = hwa[idx] + float(d.get("edge", 0.0)) + 0.05
        T = np.c_[np.asarray(B.tx)[idx], np.asarray(B.ty)[idx]]
        N = np.c_[np.asarray(B.nx)[idx], np.asarray(B.ny)[idx]]
        s = _arc(C)
        for sg in (1.0, -1.0):
            def at(o):
                return C + N * (sg * (hw + o))[:, None]
            e1 = at(EDGE)
            _strip(g, "det_concrete", at(0.0), at(0.02), zs - 0.05, zs + 0.12, s)                  # kerb
            _strip(g, "det_concrete", at(0.02), e1, zs + 0.12, zs + 0.12, s, "phys", up=True)  # edge beam top
            _strip(g, "det_concrete", e1, e1, zs + 0.12, zs - 0.48, s)                        # its face
            _strip(g, "det_concrete", e1, at(-0.15), zs - 0.48, zs - 0.48, s)                 # soffit of the overhang
            _strip(g, "det_concrete", at(-0.15), at(-0.15), zs - 0.48, zs - THICK, s)         # outer girder
            _rail_w(g, at(0.32), N * sg, zs + 0.1)
            rp = at(EDGE - 0.12)                                                              # railing
            for h in (1.12, 0.75, 0.42):
                g.tube("det_metal", np.c_[rp, zs + 0.1 + h], 0.028, sides=4)
            for q in range(len(s)):
                g.box("det_metal", (rp[q][0], rp[q][1], zs[q] + 0.1), (0.05, 0.05, 1.12), uv_full=True)
        # the soffit: seen from the road below
        _strip(g, "det_concrete", C + N * (hw + EDGE - 0.15)[:, None], C - N * (hw + EDGE - 0.15)[:, None], zs - THICK, zs - THICK, s)
        for k, sg in ((0, -1.0), (-1, 1.0)):                    # abutments: across under each end, wing walls back
            t, nn = T[k], N[k]
            W = 2 * (hw[k] + EDGE)
            pr = [C[k] + nn * (W / 2) * a - t * sg * 1.2 for a in (-1, -0.5, 0, 0.5, 1)]
            zg = min(B.ground(float(p[0]), float(p[1])) for p in pr) - 1.0
            yaw = math.atan2(t[1], t[0])
            top = zs[k] - THICK + 0.02
            c = C[k] - t * sg * 0.2
            if top > zg + 0.2:
                g.box("det_concrete", (c[0], c[1], zg), (0.9, W, top - zg), yaw=yaw, tile=3.0, group="phys")
            for a in (-1, 1):
                q = C[k] + nn * a * (hw[k] + EDGE - 0.15) + t * sg * 2.6
                zq = min(B.ground(float(p[0]), float(p[1])) for p in (q + nn * a, C[k] + nn * a * (W / 2 + 0.6))) - 1.2
                zq = min(zq, zs[k] - 2.0)
                g.box("det_concrete", (q[0], q[1], zq), (5.6, 0.35, zs[k] + 0.1 - zq), yaw=yaw, tile=3.0, group="phys")
        n += 1
        log("loop deck span at (%.0f, %.0f): %.0f m, %.1f - %.1f m" % (d["at"][0], d["at"][1], s[-1], zs.min(), zs.max()))
    return n


def build(B, S, rail=None):'''
assert s.count(old) == 1
s = s.replace(old, new)
open("bridges_auto.py", "w", encoding="utf-8").write(s)

s = open("detail_build.py", encoding="utf-8").read()
old = '''            BA_.build(B, B.S, ctx.get("railway"))             # the decks from OSM, with their physics'''
new = '''            BA_.build(B, B.S, ctx.get("railway"))             # the decks from OSM, with their physics
            BA_.loop_decks(B, ctx.get("streets") or {}, log=lambda *a_: print("[track]", *a_))   # v101: the loop over itself'''
assert s.count(old) == 1
s = s.replace(old, new)
open("detail_build.py", "w", encoding="utf-8").write(s)
print("ok")
