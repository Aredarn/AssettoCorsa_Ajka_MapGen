# v101 point 10: bridges over the loop road (road 8 over 8313 past Marko, the Veszprem loop): not cut at the loop, clear it
s = open("streets.py", encoding="utf-8").read()
old = '''        _, d = near_loop(P)
        on_loop = d < hw * 0.8                         # this piece IS the loop road
'''
new = '''        _, d = near_loop(P)
        on_loop = d < hw * 0.8                         # this piece IS the loop road
        if int(e["id"]) in auto_ and on_loop.any() and on_loop.mean() < 0.5:
            # v101: a bridge OVER the loop road (road 8 over 8313 past Marko, Veszprem's loop): the samples above the loop
            # are not the loop - the way stays whole and becomes its deck (it was cut there: no deck, a level crossing)
            on_loop = np.zeros(len(P), bool)
'''
assert s.count(old) == 1
s = s.replace(old, new)
open("streets.py", "w", encoding="utf-8").write(s)

s = open("bridges_auto.py", encoding="utf-8").read()
old = 'def pins(S, mask, z, rail=None, near_loop=None, hw=4.0, log=print):'
new = 'def pins(S, mask, z, rail=None, near_loop=None, hw=4.0, log=print, loop=None):'
assert s.count(old) == 1
s = s.replace(old, new)
old = '''        msg = solve_line(P, ref, s, req, (min(cs), max(cs)))
        log("bridge %s over %s: %s" % ([decks[q]["ids"] for q in ks], txt or "a valley", msg))'''
new = '''        # v101: the loop road under a deck (loop = (its centre line (n, 2), its heights)): the deck clears it
        if loop is not None:
            for kd in ks:
                ii = np.array([q for q, r in enumerate(ref) if r[0] == "d" and r[1] == kd])
                for sc, zu, h in under_loop(P[ii], s[ii], loop, hw):
                    req.append((sc - h, sc + h, zu + CLEAR_ROAD + THICK, 1.0))
                    txt.append("the loop road at %.1f m" % zu)
                    zf = decks[kd].get("z_fixed")
                    if zf is not None:                 # (a dual carriageway's own height line: said if it is too low)
                        L_ = _arc(np.asarray(decks[kd]["P"], float))
                        zz = float(np.interp(sc - s[ii].min(), L_, zf))
                        if zz < zu + CLEAR_ROAD + THICK - 0.3:
                            log("bridge %s: its dual height line is %.1f m over the loop road under it (wants %.1f)" % (
                                decks[kd]["ids"], zz - zu, CLEAR_ROAD + THICK))
        msg = solve_line(P, ref, s, req, (min(cs), max(cs)))
        log("bridge %s over %s: %s" % ([decks[q]["ids"] for q in ks], txt or "a valley", msg))'''
assert s.count(old) == 1
s = s.replace(old, new)
old = '''def pins(S, mask, z, rail=None, near_loop=None, hw=4.0, log=print, loop=None):'''
new = '''def under_loop(Pd, sd, loop, hw):
    """where the loop road runs under a deck line Pd (arc sd): [(arc, loop height, half length along the deck)]"""
    LP, LZ = np.asarray(loop[0], float), np.asarray(loop[1], float)
    d0, d1 = Pd.min(0) - 30.0, Pd.max(0) + 30.0
    idx = np.nonzero(((LP > d0) & (LP < d1)).all(1))[0]
    out = []
    if len(idx) < 2:
        return out
    for run in np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1):
        if len(run) < 2:
            continue
        Q, ZQ = LP[run], LZ[run]
        for i, t, j, u in _segx(Pd, Q, -1e-6):
            v1, v2 = Pd[i + 1] - Pd[i], Q[j + 1] - Q[j]
            sn = abs(v1[0] * v2[1] - v1[1] * v2[0]) / max(np.hypot(*v1) * np.hypot(*v2), 1e-9)
            out.append((sd[i] + t * (sd[i + 1] - sd[i]), ZQ[j] * (1 - u) + ZQ[j + 1] * u, min((hw + 1.0) / max(sn, 0.3), 14.0)))
    return out


def pins(S, mask, z, rail=None, near_loop=None, hw=4.0, log=print, loop=None):'''
s = s.replace(old, new)
# piers: not on the loop road either
old = '''                free = min(float((np.hypot(*(OP - (c + N[k] * o)).T) - OH).min()) for o in (-hw[k] * 0.6, 0, hw[k] * 0.6))'''
new = '''                free = min(float((np.hypot(*(OP - (c + N[k] * o)).T) - OH).min()) for o in (-hw[k] * 0.6, 0, hw[k] * 0.6))
                if hasattr(B, "road_dist"):            # v101: nor on the loop road (a deck over it)
                    free = min([free] + [B.road_dist(float((c + N[k] * o)[0]), float((c + N[k] * o)[1])) - B.hw
                                         for o in (-hw[k] * 0.6, 0, hw[k] * 0.6)])'''
assert s.count(old) == 1
s = s.replace(old, new)
open("bridges_auto.py", "w", encoding="utf-8").write(s)

s = open("build_track.py", encoding="utf-8").read()
old = '''                                      near_loop=lambda P_: nearest_many(kd, np.asarray(P_, float)), hw=hw, log=log)'''
new = '''                                      near_loop=lambda P_: nearest_many(kd, np.asarray(P_, float)), hw=hw, log=log,
                                      loop=(np.c_[x, y], np.asarray(zr, float)))'''
assert s.count(old) == 1
s = s.replace(old, new)
open("build_track.py", "w", encoding="utf-8").write(s)
print("ok")
