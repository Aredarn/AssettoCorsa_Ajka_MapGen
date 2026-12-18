"""
classcut.py - smooth borders between the ground's materials. Every ground triangle has one material, so a wood's edge or a
field's border ran in saw teeth (v99). Here the share of each material at the vertices is worked out and the triangles are cut
where two of them are equal: the drawn border is a smooth line, the surface itself stays exactly the same.
    V2, tri2, cls2, src = cut(V, tri, cls, fixed)      src: the old triangle of each new one; fixed: triangles that keep theirs
"""
import numpy as np


def _shares(n, tri, cls, passes):
    ids, c = np.unique(cls, return_inverse=True)
    c = c.ravel()
    S = np.zeros((n, len(ids)), np.float32)
    for k in range(3):
        np.add.at(S, (tri[:, k], c), 1.0)
    S /= np.maximum(S.sum(1, keepdims=True), 1.0)
    e = np.unique(np.sort(np.vstack([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1), axis=0)
    deg = np.bincount(e.ravel(), minlength=n).astype(np.float32)
    for _ in range(passes):
        Q = np.empty_like(S)
        for j in range(S.shape[1]):
            Q[:, j] = np.bincount(e[:, 0], S[e[:, 1], j], n) + np.bincount(e[:, 1], S[e[:, 0], j], n)
        S = 0.5 * S + 0.5 * Q / np.maximum(deg, 1.0)[:, None]
    return ids, S


def cut(V, tri, cls, fixed=None, passes=1):
    V, tri, cls = np.asarray(V, float), np.asarray(tri).astype(np.int64), np.asarray(cls)
    n = len(V)
    fixed = np.zeros(len(tri), bool) if fixed is None else fixed
    ids, S = _shares(n, tri, cls, passes)
    lab = S.argmax(1)
    L = lab[tri]
    same = (L[:, 0] == L[:, 1]) & (L[:, 1] == L[:, 2])
    c0 = np.where(fixed, cls, ids[L[:, 0]])
    T, C, R = [tri[same]], [c0[same]], [np.nonzero(same)[0]]
    w = np.nonzero(~same)[0]
    if not len(w):
        return V, tri, c0, np.arange(len(tri))
    # one cut point per edge with two materials (shared by both its triangles: no cracks)
    E = np.sort(np.vstack([tri[w][:, [0, 1]], tri[w][:, [1, 2]], tri[w][:, [2, 0]]]), axis=1)
    E = E[lab[E[:, 0]] != lab[E[:, 1]]]
    key, ue = np.unique(E[:, 0] * n + E[:, 1], return_index=True)
    E = E[ue]
    a, b = E[:, 0], E[:, 1]
    f0, f1 = S[a, lab[a]] - S[a, lab[b]], S[b, lab[b]] - S[b, lab[a]]
    t = np.clip(np.where(f0 + f1 > 1e-6, f0 / np.maximum(f0 + f1, 1e-6), 0.5), 0.06, 0.94)[:, None]
    V2 = [V, V[a] * (1 - t) + V[b] * t]

    def mid(p, q):
        return n + np.searchsorted(key, np.minimum(p, q) * n + np.maximum(p, q))

    def put(t_, i_, v_):
        T.append(t_); R.append(i_)
        C.append(np.where(fixed[i_], cls[i_], ids[lab[v_]]))
    three = (L[w, 0] != L[w, 1]) & (L[w, 1] != L[w, 2]) & (L[w, 2] != L[w, 0])
    for k in range(3):                                        # corner k alone, the other two alike
        i = w[~three]
        i = i[L[i, (k + 1) % 3] == L[i, (k + 2) % 3]]
        p, q, r = tri[i, k], tri[i, (k + 1) % 3], tri[i, (k + 2) % 3]
        u, v = mid(p, q), mid(p, r)
        put(np.c_[p, u, v], i, p); put(np.c_[u, q, r], i, q); put(np.c_[u, r, v], i, q)
    i = w[three]
    if len(i):
        m = n + len(E) + np.arange(len(i))
        V2.append(V[tri[i]].mean(1))
        for k in range(3):
            p, q, r = tri[i, k], tri[i, (k + 1) % 3], tri[i, (k + 2) % 3]
            put(np.c_[p, mid(p, q), m], i, p); put(np.c_[p, m, mid(p, r)], i, p)
    return np.vstack(V2), np.vstack(T), np.concatenate(C), np.concatenate(R)


if __name__ == "__main__":
    rng = np.random.default_rng(1)
    g = np.stack(np.meshgrid(np.arange(60.), np.arange(60.)), -1).reshape(-1, 2) * 4 + rng.uniform(-1, 1, (3600, 2))
    V_ = np.c_[g, np.sin(g[:, 0] / 9) * 3]
    q = (np.arange(59)[:, None] * 60 + np.arange(59)).ravel()
    F = np.vstack([np.c_[q, q + 1, q + 61], np.c_[q, q + 61, q + 60]])
    c = V_[F].mean(1)
    k = np.where(np.hypot(c[:, 0] - 90, c[:, 1] - 110) < 70, 1, np.where(c[:, 0] + .3 * c[:, 1] > 190, 7, 0))
    fx = np.hypot(c[:, 0] - 30, c[:, 1] - 30) < 12
    A, B, D, s = cut(V_, F, k, fx)
    ar = lambda V, T: np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    print(len(F), "->", len(B), "area kept", np.isclose(np.linalg.norm(ar(V_, F), axis=1), np.bincount(s, np.linalg.norm(ar(A, B), axis=1), len(F))).all(),
          "all up", (ar(A, B)[:, 2] > 0).all(), "fixed kept", (D[fx[s]] == k[s][fx[s]]).all())
    ed = np.sort(np.vstack([B[:, [0, 1]], B[:, [1, 2]], B[:, [2, 0]]]), 1)
    _, n_ = np.unique(ed, axis=0, return_counts=True)
    print("edges with 1 triangle", (n_ == 1).sum(), "(outline 236 + its cuts); more than 2:", (n_ > 2).sum())
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1500, 750)); dr = ImageDraw.Draw(im)
    col = {0: (110, 150, 70), 1: (90, 70, 45), 7: (210, 190, 110)}
    for o, (X, T_, K) in enumerate(((V_, F, k), (A, B, D))):
        for f_, c_ in zip(X[T_][:, :, :2] * 3.1, K):
            dr.polygon([(p[0] + 750 * o, p[1]) for p in f_], fill=col[int(c_)])
    import sys
    im.save(sys.argv[1])
