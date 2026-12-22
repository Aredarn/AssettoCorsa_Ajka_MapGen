"""v100_backdrop.py - v101: the hills round Veszprem. Ajka's backdrop (trackcfg "ajka": backdrop_km 26 round the middle of its
loop) ends 4-8 km west of Veszprem; beyond the Veszprem region's 70 m corridors there was nothing, pale sky under the horizon
(the driver's picture, 2026-12-18). The veszprem region gets a backdrop of its own (veszprem_cfg.py: backdrop_km); this writes
the cells it leaves out: Ajka's disk, shrunk by SHRINK m so the two meet under one another, with the height of Ajka's coarse
ground there (build_track sinks its own 0.8 m under it).  -> cache_v100/backdrop_ajka_disk.npz (mask, z, x0, y0, cell)
Reads only the cached Terrarium tiles of cache_ajka/dem (zoom 11, the ones Ajka's backdrop was made of); no download."""
import json, math, os, glob
import numpy as np
from PIL import Image
from pyproj import Transformer
H = os.path.dirname(os.path.abspath(__file__)); os.chdir(H)
OX, OY, BASE = 689700.0, 5220500.0, 145.0
R_AJKA, SHRINK, CELL = 26000.0, 300.0, 60.0
TM = Transformer.from_crs(4326, 32633, always_xy=True); LL = Transformer.from_crs(32633, 4326, always_xy=True)
r = np.array(json.load(open("cache_ajka/route.json")))[:, :2]
P = np.c_[TM.transform(r[:, 0], r[:, 1])] - [OX, OY]
cx, cy = (P[:, 0].min() + P[:, 0].max()) / 2, (P[:, 1].min() + P[:, 1].max()) / 2
R = R_AJKA - SHRINK
x0, y0 = math.floor((cx - R) / CELL) * CELL, math.floor((cy - R) / CELL) * CELL
n = int(2 * R / CELL) + 3
X, Y = np.meshgrid(x0 + CELL * (np.arange(n) + 0.5), y0 + CELL * (np.arange(n) + 0.5))
mask = np.hypot(X - cx, Y - cy) < R
# Terrarium zoom 11 from the cached tiles
T = {}
for f in glob.glob("cache_ajka/dem/terrarium_11_*_*.png"):
    _, _, tx, ty = os.path.basename(f)[:-4].split("_")
    a = np.asarray(Image.open(f).convert("RGB"), np.float32)
    T[(int(tx), int(ty))] = a[..., 0] * 256.0 + a[..., 1] + a[..., 2] / 256.0 - 32768.0
lon, lat = LL.transform(X.ravel() + OX, Y.ravel() + OY)
N = 2 ** 11 * 256.0
px = (np.asarray(lon) + 180.0) / 360.0 * N - 0.5
py = (1.0 - np.arcsinh(np.tan(np.radians(np.asarray(lat)))) / np.pi) / 2.0 * N - 0.5
z = np.full(px.shape, np.nan)
ix, iy = np.floor(px).astype(int), np.floor(py).astype(int)
fx, fy = px - ix, py - iy


def h(ixq, iyq):
    out = np.full(ixq.shape, np.nan)
    for (tx, ty), a in T.items():
        k = (ixq // 256 == tx) & (iyq // 256 == ty)
        out[k] = a[iyq[k] % 256, ixq[k] % 256]
    return out


z = (h(ix, iy) * (1 - fx) * (1 - fy) + h(ix + 1, iy) * fx * (1 - fy) + h(ix, iy + 1) * (1 - fx) * fy + h(ix + 1, iy + 1) * fx * fy) - BASE
z = z.reshape(X.shape)
miss = mask & np.isnan(z)
print("Ajka backdrop centre (%.0f, %.0f), disk r %.0f m, %d cells of %.0f m, without height %d" % (cx, cy, R, mask.sum(), CELL, miss.sum()))
np.savez_compressed("cache_v100/backdrop_ajka_disk.npz", mask=mask, z=np.where(mask, z, np.nan).astype("f4"), x0=x0, y0=y0, cell=CELL)
print("-> cache_v100/backdrop_ajka_disk.npz")
