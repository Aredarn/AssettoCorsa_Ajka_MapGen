import ast
f = "detail_build.py"; s = open(f, encoding="utf-8").read()
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:80]); s = s.replace(a, b)
rep('''                    T_ = V[F]
                    i_ = np.nonzero(~bad & (np.ptp(T_[:, :, :2], axis=1).max(1) > 1.2)''', '''                    T_ = V[F]
                    hang_ = np.zeros(len(F), bool)
                    i_ = np.nonzero(~bad & (np.ptp(T_[:, :, :2], axis=1).max(1) > 1.2)''')
rep('''                        bad[i_] |= (road_k[po_] == kk_) & (p_[:, 2] < road_z[po_] + 3.8) & (p_[:, 2] > road_z[po_] - 0.3)
''', '''                        in_ = (road_k[po_] == kk_) & (p_[:, 2] < road_z[po_] + 3.8) & (p_[:, 2] > road_z[po_] - 0.3)
                        for nb_ in (1, -1, 2 ** 21, -2 ** 21):      # (a metre in from the edge: a rail along the edge stays whole)
                            in_ &= road_k[np.clip(np.searchsorted(road_k, kk_ + nb_), 0, len(road_k) - 1)] == kk_ + nb_
                        hang_[i_] |= in_
                    for q_ in np.nonzero(hang_)[0]:                 # (the rail in a narrow median has both lanes' cells round it)
                        bad[q_] = not self.in_median(float(cen[q_, 0]), float(cen[q_, 1]))
''')
ast.parse(s); open(f, "w", encoding="utf-8", newline="\n").write(s); print("ok")
