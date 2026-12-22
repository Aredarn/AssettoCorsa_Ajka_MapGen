s = open("bridges_auto.py", encoding="utf-8").read()
def r(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:90])
    s = s.replace(a, b)
r('''        msg = solve_line(P, ref, s, req, (min(cs), max(cs)))
        log("bridge %s over %s: %s" % ([decks[q]["ids"] for q in ks], txt or "a valley", msg))
''', '''        ring_up(P, ref, s, req, min(cs), max(cs))
        msg = solve_line(P, ref, s, req, (min(cs), max(cs)))
        log("bridge %s over %s: %s" % ([decks[q]["ids"] for q in ks], txt or "a valley", msg))
''')
r('''    if loop is not None:                               # v101: where a street passes over the loop (streets.own_level)
''', '''    def ring_up(P, ref, s, req, c0, c1):
        """v101: a roundabout right behind a deck (road 73 over Veszprem's ring road: 24 m from it, 19 % down to it): the
        elevation data has the cutting there. Its side at the bridge comes up until RING_GRADE does, tilted about its far
        side, so the other arms keep their heights; it is pinned to that plane."""
        for e, gap in ((0, c0 - s[0]), (-1, s[-1] - c1)):
            if gap > 80.0 or ref[e][0] != "w" or not req:
                continue
            p, g0 = P[e], off[ref[e][1]] + ref[e][2]
            up = max(zq - RING_GRADE * max((a - s[0]) if e == 0 else (s[-1] - b), 0.0) for a, b, zq, sg in req if sg > 0) - zb[g0] \\
                if any(q[3] > 0 for q in req) else 0.0
            rg = [n for n, w in enumerate(ways) if w.get("ring")]
            grp = [n for n in rg if np.hypot(*(np.asarray(ways[n]["P"]) - p).T).min() < 3.0]
            if up < 0.3 or not grp:
                continue
            for _ in range(8):                         # the ring's other pieces, end to end
                pe = np.array([ways[n]["P"][q] for n in grp for q in (0, -1)])
                more = [n for n in rg if n not in grp and
                        min(np.hypot(*(pe - ways[n]["P"][q]).T).min() for q in (0, -1)) < 2.0]
                if not more:
                    break
                grp += more
            ix = np.concatenate([np.arange(off[n], off[n + 1]) for n in grp])
            if mask[ix].any() or any(np.hypot(*(np.asarray(rb["c"]) - p)) < rb["r_out"] + 8.0 for rb in S.get("rbs") or ()):
                log("bridge: the roundabout %.0f m behind it keeps its height (%.1f m short of a gentle approach)" % (gap, up))
                continue
            up = min(up, 6.0)
            X = np.c_[S["sx"][ix], S["sy"][ix]] - p
            ab = np.linalg.lstsq(np.c_[X, np.ones(len(ix))], zb[ix], rcond=None)[0][:2]
            ab *= min(1.0, 0.06 / max(float(np.hypot(*ab)), 1e-9))
            far = float((X @ ab).max())
            ab *= max(0.0, 1.0 - up / far) if far > 0.1 else 1.0
            zn = zb[g0] + up + X @ ab
            log("bridge: the roundabout %.0f m behind it comes up %.1f m at the bridge, %+.1f m at its far side" % (
                gap, up, float((zn - zb[ix])[np.argmax(np.hypot(*X.T))])))
            z[ix] = zb[ix] = zn
            mask[ix] = True
            for q, rf in enumerate(ref):               # the street between them with it
                if rf[0] == "w" and ((s[q] <= c0) if e == 0 else (s[q] >= c1)):
                    zb[off[rf[1]] + rf[2]] += up

    if loop is not None:                               # v101: where a street passes over the loop (streets.own_level)
''')
r('''SINK = 2.5 ''', '''RING_GRADE = 0.05      # from a deck down to a roundabout right behind it
SINK = 2.5 ''')
r('''        g.add(mat, V, np.vstack([F, F[:, [0, 2, 1]]]), UV, group)


def _rail_w''', '''        # (each side its own corners: shared ones had the two sides' normals cancel out - dark and light saw teeth on girders)
        g.add(mat, np.vstack([V, V]), np.vstack([F, F[:, [0, 2, 1]] + len(V)]), np.vstack([UV, UV]), group)


def _rail_w''')
open("bridges_auto.py", "w", encoding="utf-8").write(s)
print("ok")
