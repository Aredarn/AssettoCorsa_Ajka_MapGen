s = open("build_track.py", encoding="utf-8").read()
a = '''                write_grass_fx(ac_dir, det_kn5_mats, lu is not None)
'''
assert s.count(a) == 1
s = s.replace(a, a + '''            try:
                import road_clear                            # v101: for bridges/v101/onroad.py (nothing on a carriageway)
                road_clear.write_ref(os.path.join(os.path.dirname(os.path.abspath(ac_dir)), "onroad_ref.npz"), det_prep.get("streets") if det_prep is not None else None)
            except Exception as e:  # noqa
                log("onroad_ref not written:", e)
''')
open("build_track.py", "w", encoding="utf-8", newline="\n").write(s)
s = open("ac_package.py", encoding="utf-8").read()
a = '"det_edge", "det_car", "det_lamp", '
assert s.count(a) == 1; open("bridges/bak101/ac_package.py.v101br12", "w", encoding="utf-8", newline="\n").write(s)
s = s.replace(a, '"det_edge", "det_car", "det_lamp", "det_sig", '); open("ac_package.py", "w", encoding="utf-8", newline="\n").write(s)
# the check
s = open("bridges/v101/onroad.py", encoding="utf-8").read()
def r(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)
r('''One line per spot (pieces of one kind within 3 m).''', '''Explained and counted apart: the barrier on the middle line of a dual carriageway, things on a car park (<out>/onroad_ref.npz of the
region's build, road_clear.write_ref; --ref file).
One line per spot (pieces of one kind within 3 m).''')
r('''out, files = sys.argv[1], sys.argv[2:]
''', '''av = sys.argv[1:]; REF = None
if "--ref" in av: i = av.index("--ref"); REF = np.load(av[i + 1]); del av[i:i + 2]
out, files = av[0], av[1:]
def in_lot(P):
    r = np.zeros(len(P), bool)
    if REF is None: return r
    for Q in np.split(REF["lots"], np.cumsum(REF["lot_n"])[:-1]) if len(REF["lot_n"]) else ():
        k = np.nonzero(((P > Q.min(0) - 1) & (P < Q.max(0) + 1)).all(1) & ~r)[0]
        if not len(k): continue
        p = P[k]; c = np.zeros(len(k), bool); d = np.full(len(k), 1e9)
        for a, b in zip(Q, np.roll(Q, -1, axis=0)):
            m = (a[1] > p[:, 1]) != (b[1] > p[:, 1])
            if m.any(): c[m] ^= p[m, 0] < (b[0] - a[0]) * (p[m, 1] - a[1]) / (b[1] - a[1]) + a[0]
            e = b - a; t = np.clip(((p - a) @ e) / max(float(e @ e), 1e-9), 0, 1); d = np.minimum(d, np.hypot(*(p - a - t[:, None] * e).T))
        r[k[c | (d < 1.0)]] = True
    return r
def on_median(P, w):
    r = np.zeros(len(P), bool)
    if REF is None: return r
    for M in np.split(REF["med"], np.cumsum(REF["med_n"])[:-1]) if len(REF["med_n"]) else ():
        k = np.nonzero(((P > M.min(0) - w) & (P < M.max(0) + w)).all(1) & ~r)[0]
        for s in range(0, len(k), 3000):
            q = P[k[s:s + 3000]]; d = np.full(len(q), 1e9); N = M[((M > q.min(0) - 30) & (M < q.max(0) + 30)).all(1)]
            if len(N) < 2: continue
            for a, b in zip(N[:-1], N[1:]):
                e = b - a
                if e @ e > 900: continue
                t = np.clip(((q - a) @ e) / max(float(e @ e), 1e-9), 0, 1); d = np.minimum(d, np.hypot(*(q - a - t[:, None] * e).T))
            r[k[s:s + 3000][d < w]] = True
    return r
''')
r('''        if q.any(): H[kind(mt)].append((np.c_[P[q], dz[q]], np.full(q.sum(), mt, object)))
''', '''        if not q.any(): continue
        R, kd = np.c_[P[q], dz[q]], kind(mt); lot = in_lot(R[:, :2]) if kd[0] in HARD + ("5",) else np.zeros(len(R), bool)
        med = on_median(R[:, :2], 0.75) & ~lot if mt.startswith(("det_metal", "det_concrete", "det_delin")) and kd[0] in HARD else np.zeros(len(R), bool)
        for kd2, m in ((kd, ~lot & ~med), ("8 explained: barrier in the middle of a dual carriageway", med), ("9 explained: on a car park", lot)):
            if m.any(): H[kd2].append((R[m], np.full(m.sum(), mt, object)))
''')
open("bridges/v101/onroad.py", "w", encoding="utf-8", newline="\n").write(s)
