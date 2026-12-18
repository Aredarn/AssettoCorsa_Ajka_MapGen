"""v100_maskfill.py - heights of the cells of cache_v100/ground_*.npz that the DTM does not give: from the v99 ground (cache_shared), then the nearest known cell."""
import numpy as np
for n in ("ajka_ext", "bakony2", "papa", "veszprem"):
    f = "cache_v100/ground_%s.npz" % n; g = {k: v for k, v in np.load(f).items()}; m, z = g["mask"], g["z"]; bad = m & np.isnan(z); n0 = int(bad.sum())
    try: o = np.load("cache_shared/ground_%s.npz" % n)
    except FileNotFoundError: o = None
    if o is not None and "z" in o:
        c = float(o["cell"]); i, j = np.nonzero(bad); a = np.floor((g["y0"] + 20. * i + 10 - o["y0"]) / c).astype(int); b = np.floor((g["x0"] + 20. * j + 10 - o["x0"]) / c).astype(int)
        k = (a >= 0) & (b >= 0) & (a < o["mask"].shape[0]) & (b < o["mask"].shape[1]); v = np.full(len(i), np.nan); oz = o["z"]; v[k] = np.where(o["mask"][a[k], b[k]], oz[a[k], b[k]], np.nan); z[i, j] = v
    n1 = int((m & np.isnan(z)).sum()); it = 0
    while (m & np.isnan(z)).any() and it < 400:
        p = np.pad(z, 1, constant_values=np.nan); s = np.stack([p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]]); w = ~np.isnan(s); q = np.where(w.any(0), np.nansum(s, 0) / np.maximum(w.sum(0), 1), np.nan); z = np.where(m & np.isnan(z), q, z); it += 1
    g["z"] = z.astype("f4"); np.savez_compressed(f, **g); v = z[m]; print("%s: no DTM %d cells, after v99 ground %d, after neighbours %d (%d steps) | z %.0f..%.0f m" % (n, n0, n1, int(np.isnan(v).sum()), it, np.nanmin(v) + 145, np.nanmax(v) + 145))
