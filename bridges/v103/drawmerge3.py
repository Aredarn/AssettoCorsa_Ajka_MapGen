"""drawmerge3.py <out.kn5> <in.kn5>: bridges/v101/drawmerge.py with larger groups (v103, perf-bench's steps 1 and 3; measured by perf-bench: a draw call costs the main thread
1.0-1.5 microseconds). Things with a draw distance are joined by square cells: 800 m (drawn to ~1 km), 1500 m (~2 km), 3000 m (beyond); what is always drawn keeps
the old rule with a higher price on draw calls. Ajka centre on paper: 3417 -> 2251 draw calls of its own file, +1.1 M triangles. The checks are drawmerge.py's."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "v101"))
import drawmerge as D
import plan_merge as P

_old = P.plan


def plan(names, H, mats):
    P.K = 200000.0
    out = [q for q in _old(names, H, mats) if q[0][1] <= 0]
    G = {}
    for i, (n, h) in enumerate(zip(names, H)):
        if h[0] != 1 or not (h[15] and h[3] and h[1]) or h[4] or h[6] == 0 or mats[int(h[7])] in P.KEEP or h[6] >= (P.BIG_PHYS if n[:1].isdigit() else P.BIG):
            continue
        k = P.lod_class(h[10], h[14])
        if k > 0:
            s = 800.0 if k <= 900 else 1500.0 if k <= 2200 else 3000.0
            G.setdefault((int(h[7]), k, int(h[2]), int(h[8]), float(h[9]), int(h[11] // s), int(h[13] // s)), []).append(i)
    for k, ix in G.items():
        st = [np.array(ix)]
        while st:
            g = st.pop()
            if H[g, 5].sum() > P.NV or H[g, 6].sum() > P.NT:
                if len(g) < 2:
                    continue
                a = 11 if np.ptp(H[g, 11]) > np.ptp(H[g, 13]) else 13
                o = g[np.argsort(H[g, a], kind="stable")]
                w = np.cumsum(H[o, 6] + 50)
                q = int(np.clip(np.searchsorted(w, w[-1] / 2), 1, len(o) - 1))
                st += [o[:q], o[q:]]
            elif len(g) > 1:
                out.append((k[:5], g))
    return out


P.plan = plan
if __name__ == "__main__":
    D.main(sys.argv[1], sys.argv[2])
