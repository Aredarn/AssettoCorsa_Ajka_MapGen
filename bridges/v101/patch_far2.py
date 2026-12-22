import ast
f="bridges/v101/farcut.py"; s=open(f,encoding="utf-8").read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
r('''    B8 = np.unique(((K // 2 ** 18) // 16) * 2 ** 18 + (K % 2 ** 18) // 16); hit = {}
''','''    B = np.unique(((K // 2 ** 18) // 16) * 2 ** 18 + (K % 2 ** 18) // 16); bx, by = B // 2 ** 18, B % 2 ** 18; o0 = np.array([bx.min(), by.min()])      # (8 m blocks with a road, summed up)
    S = np.zeros((bx.max() - o0[0] + 2, by.max() - o0[1] + 2), np.int32); S[bx - o0[0] + 1, by - o0[1] + 1] = 1; S = S.cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32); hit = {}; lim = np.array(S.shape) - 1
    def meets(T):
        a = np.clip((np.floor(T[:, :, :2].min(1) / C).astype(np.int64) + 2 ** 17) // 16 - o0, 0, lim); b = np.clip((np.floor(T[:, :, :2].max(1) / C).astype(np.int64) + 2 ** 17) // 16 - o0 + 1, 0, lim)
        return S[b[:, 0], b[:, 1]] - S[a[:, 0], b[:, 1]] - S[b[:, 0], a[:, 1]] + S[a[:, 0], a[:, 1]] > 0
''')
r('''            for s in range(0, len(T), 3000):
                for k, z, i in cells(T[s:s + 3000], K):
                    p = np.searchsorted(K, k); d = z - Z[p]; g = (d > 0.005) & (d < 12.0); bad[np.unique(i[g]) + s] = True
''','''            w = np.nonzero(meets(T))[0]
            for s in range(0, len(w), 3000):
                for k, z, i in cells(T[w[s:s + 3000]], K):
                    p = np.searchsorted(K, k); d = z - Z[p]; g = (d > 0.005) & (d < 12.0); bad[w[np.unique(i[g]) + s]] = True
''')
r('''    print("road cells", len(K), flush=True)
''','''    print("road cells %d, %.0f s" % (len(K), time.time() - t0), flush=True)
''')
r("    F = sorted(glob.glob(src","    t0 = time.time(); F = sorted(glob.glob(src"); r("import glob, mmap, os, struct, sys, collections","import glob, mmap, os, struct, sys, collections, time")
r('if g == f) for f in F}, flush=True)','if g == f) for f in F}, "%.0f s" % (time.time() - t0), flush=True)')
r('100 * cov.mean()), flush=True)','100 * cov.mean()), "%.0f s" % (time.time() - t0), flush=True)')
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
