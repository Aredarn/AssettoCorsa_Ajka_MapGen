"""seam_paint.py <merged track dir> [<out dir>] - where two regions meet, both paint the same road: double centre and edge lines. The later region's line pieces
(det_paint, det_edge) that lie on an earlier region's road AND within 1 m of a line that this earlier region has there are taken out (their triangles
collapse to a point: same file size, nothing else moves). Without <out dir> it only counts. Input files are never written."""
import glob, os, re, shutil, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bridges"))
import kn5r
ORDER = ["ajka_devecser", "ajka_ext", "bakony_region", "papa_region", "veszprem_region"]
LINE = ("det_paint", "det_edge")
def key(x, y): return (np.floor(x).astype(np.int64) + 2 ** 20) * 2 ** 21 + np.floor(y).astype(np.int64) + 2 ** 20
def cells(t, step=0.7):
    """1 m cells (with heights) under triangles"""
    e = np.ptp(t[:, :, :2], axis=1).max(1); K, Z = [], []
    n = np.clip(np.ceil(e / step), 1, 40).astype(int)
    for m in np.unique(n):
        u = t[n == m]; i, j = np.meshgrid(np.arange(m + 1), np.arange(m + 1)); q = i + j <= m; a, b = i[q] / m, j[q] / m; c = 1 - a - b
        P = (u[:, None, 0] * c[None, :, None] + u[:, None, 1] * a[None, :, None] + u[:, None, 2] * b[None, :, None]).reshape(-1, 3)
        K.append(key(P[:, 0], P[:, 1])); Z.append(P[:, 2])
    k, i = np.unique(np.concatenate(K), return_index=True); return k, np.concatenate(Z)[i]
def has(S, k, z, dz):
    if not len(S[0]): return np.zeros(len(k), bool)
    p = np.minimum(np.searchsorted(S[0], k), len(S[0]) - 1); return (S[0][p] == k) & (np.abs(S[1][p] - z) < dz)
def main(D, out=None):
    R, L = (np.zeros(0, np.int64), np.zeros(0)), (np.zeros(0, np.int64), np.zeros(0)); tot = []
    F = sorted(glob.glob(D + "/*scenery*.kn5"), key=lambda f: [i for i, o in enumerate(ORDER) if o in f])
    for f in F:
        road, line, cut = [], [], []
        for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(f):
            isr = re.match(r"^\d+ROAD", nm) and mt != "tree_collision"
            if not isr and mt not in LINE: continue
            X = kn5r.xyz(A); t = X[I.astype(np.int64)]
            live = (I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2])        # (pieces taken out before do not count)
            if isr: road.append(t); continue
            c = t.mean(1); k = key(c[:, 0], c[:, 1]); on = has(R, k, c[:, 2], 0.6) & live
            if on.any():
                near = np.zeros(len(k), bool)
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1): near |= has(L, key(c[:, 0] + dx, c[:, 1] + dy), c[:, 2], 0.6)
                on &= near
                if on.any():
                    cut.append((I.__array_interface__["data"][0] - np.frombuffer(I.base, np.uint8).__array_interface__["data"][0], I.shape, np.nonzero(on)[0], np.array(I[on, 0])))
                    tot.append(np.c_[c[on][:, :2], np.full(on.sum(), F.index(f))]); t = t[~on]
            line.append(t)
        print("%s: %d line triangles over another region's lines" % (os.path.basename(f), sum(len(c[2]) for c in cut)), flush=True)
        if out and cut:
            p = os.path.join(out, os.path.basename(f)); shutil.copyfile(f, p); m = np.memmap(p, np.uint8, "r+")
            for o, sh, w, v in cut:
                J = np.ndarray(sh, "<u2", m, o); J[w] = v[:, None]
            m.flush(); del m
        for S, t in ((0, road), (1, line)):
            if not t: continue
            k, z = cells(np.vstack(t)); old = R if S == 0 else L; k2 = np.r_[old[0], k]; z2 = np.r_[old[1], z]; k2, i = np.unique(k2, return_index=True)
            if S == 0: R = (k2, z2[i])
            else: L = (k2, z2[i])
    if tot:
        T = np.vstack(tot); c, n = np.unique(np.floor(T[:, :2] / 200).astype(int), axis=0, return_counts=True)
        for i in np.argsort(-n)[:40]: print("  (%d, %d): %d" % (*((c[i] + .5) * 200), n[i]))
if __name__ == "__main__": main(*sys.argv[1:3])
