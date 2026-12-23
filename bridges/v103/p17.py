f="bridges/v103/terrlod.py"; s=open(f,encoding="utf-8").read()
def rep(a,b):
    global s; assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
rep('''    tmp = out + ".lod.tmp"
''','''    # narrow strips (the patches between two regions) would shrink to nothing: they stay as they are, drawn at any distance
    pa = lambda t: 0.5 * np.abs((t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 2] - t[:, 0, 2]) - (t[:, 2, 0] - t[:, 0, 0]) * (t[:, 1, 2] - t[:, 0, 2]))      # noqa: E731
    near_a = pa(P[F]); keep_t = np.zeros(len(F), bool); left_a = 0.0
    for i in np.unique(OW[OW >= 0]):
        t = np.nonzero(OW == i)[0]; g_ = t[good[t]]
        T = np.unique(np.sort(C[g_], axis=1), axis=0) if len(g_) else np.zeros((0, 3), np.int64)
        fa = float(pa(W[T][:, :, :3].astype(float)).sum()) if len(T) else 0.0
        if fa < 0.75 * float(near_a[t].sum()) and len(t) < 40000:
            keep_t[t] = True; left_a += float(near_a[t].sum()); take.remove(int(i))
    if keep_t.any():
        k_ = ~keep_t; F, M, CS, LY, OW, C, good, cen, ckey = (q[k_] for q in (F, M, CS, LY, OW, C, good, cen, ckey))
    tmp = out + ".lod.tmp"
''')
rep('''shoulders=len(shoulder), mb=''','''shoulders=len(shoulder), strips=[int(keep_t.sum()), round(left_a)], mb=''')
rep('''-> %d MB, %.0f s" % (r_["file"]''','''-> %d MB, narrow strips left as they are: %d triangles, %.0f s" % (r_["file"]''')
rep('''*r_["mb"], time.time() - t0''','''*r_["mb"], int(keep_t.sum()), time.time() - t0''')
open(f,"w",encoding="utf-8").write(s); compile(s,f,"exec"); print("ok")
