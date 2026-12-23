"""addpatch_lm.py: bridges/v99/addpatch.py with less memory (v102: Veszprem's ground came to 90 million cells at once and ran into the limit).
The cells are worked out strip by strip (the cell number grows with x, so the strips only have to be put one after the other); the result is the same.
Test: addpatch_lm.py --test"""
import sys, runpy, numpy as np
sys.path[:0] = ['.', 'bridges/v99']
import seam_fill as SL
_old, _low0, G, K = SL._raster, SL._low, SL.G, SL.K
MOST = 12_000_000


def _low(L):
    """sorted lists, many cells: range by range"""
    n = sum(len(q[0]) for q in L)
    if n <= MOST or len(L) < 2 or not all(np.all(q[0][1:] >= q[0][:-1]) for q in L):
        return _low0(L)
    big = max(L, key=lambda q: len(q[0]))[0]
    cut = [np.iinfo(np.int64).min] + [int(v) for v in big[MOST // 2::MOST // 2]] + [np.iinfo(np.int64).max]
    o = []
    for a, b in zip(cut[:-1], cut[1:]):
        o.append(_low0([(k[i:j], z[i:j]) for k, z in L for i, j in [np.searchsorted(k, [a, b])]]))
    return np.concatenate([q[0] for q in o]), np.concatenate([q[1] for q in o])


def _raster(T, wide=None):
    if not len(T):
        return _low0([])
    x0, x1 = T[:, :, 0].min(1), T[:, :, 0].max(1)
    a = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2 / G ** 2          # cells per triangle, for even strips
    o = np.argsort(x0); c = np.cumsum(a[o] + 4); n = int(c[-1] // (wide or MOST / 3)) + 1
    ix = np.unique(np.floor(x0[o][np.searchsorted(c, c[-1] * np.arange(1, n) / n)] / G).astype(np.int64))
    ix = np.r_[np.int64(np.floor(x0.min() / G)) - 2, ix, np.int64(np.floor(x1.max() / G)) + 2]
    ks, zs = [], []
    for i, j in zip(ix[:-1], ix[1:]):
        m = (x1 >= i * G - 1e-6) & (x0 <= j * G + 1e-6)
        if m.any():
            k, z = _old(T[m]); p, q = np.searchsorted(k, [(i + K // 2) * K, (j + K // 2) * K]); ks.append(k[p:q].copy()); zs.append(z[p:q].copy())
    return np.concatenate(ks), np.concatenate(zs)


if sys.argv[1:] == ['--test']:
    r = np.random.default_rng(1); c = r.uniform(0, 900, (9000, 1, 3)); T = c + r.uniform(-14, 14, (9000, 3, 3))
    a, b = _old(T), _raster(T, 2e5); same = lambda a, b: bool(np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1]))
    print('cells', len(a[0]), len(b[0]), 'same', same(a, b))
    d = _old(T[:3000] + [40, 9, 1]); MOST = 200000; print('joined', same(_low0([a, d]), _low([a, d]))); sys.exit()
SL._low, SL._raster = _low, _raster
# papa's kn5 holds v101's patches along the whole outer edge of Veszprem (rimpatch): as a neighbour it made all of the town a border zone (10 000 squares
# instead of 3 000). It counts as ground that is there, not as a border: its first reading (the one that looks for the border) gives nothing
import seam_fit as SF
_km, _seen, MINE = SF.kn5_meshes, set(), sys.argv[2]


# papa as the one being mended (v103): the patches rimpatch gave it all round Veszprem are ground, but no border of papa's: '<papa>#rim' in the list of the
# others stands for them. RIM = the kn5 as papa's build left it (its mesh names are papa's own)
import os
RIM = os.environ.get('RIM'); OWN = {q[0] for q in _km(RIM)} if RIM else None


class _Rim(str):                                              # the real name (new meshes must not get it again), but not ground to seam_fill._ground
    def __contains__(self, k):
        return k == 'FAR' or str.__contains__(self, k)


def _meshes(path):
    if OWN and path.endswith('#rim'):
        if path not in _seen:
            _seen.add(path); return iter(())
        return (q for q in _km(path[:-4]) if q[0] not in OWN)
    if OWN and path == MINE:
        return (q if q[0] in OWN else (_Rim(q[0]), 'rim_patch_elsewhere', q[2], q[3]) for q in _km(path))
    if 'papa_region' in path and path != MINE and path not in _seen:          # (v103: not when papa itself is the one being mended)
        _seen.add(path); print('border zone without', path); return iter(())
    return _km(path)


SF.kn5_meshes = _meshes
sys.argv = ['addpatch.py'] + sys.argv[1:]
runpy.run_path('bridges/v99/addpatch.py', run_name='__main__')
