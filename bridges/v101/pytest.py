import sys, json, numpy as np, pyproj, collections
sys.path[:0] = ['.']
import plant_yard as PY
import ajka_landmarks as AL0
AL0._cap = lambda *a, **k: None   # (Blender only: mathutils)
class G:
    def __init__(s): s.c = collections.Counter(); s.far = False
    def quad(s, mat, *a, **k): s.c[mat] += 2
    def tri(s, mat, *a, **k): s.c[mat] += 1
    def box(s, mat, *a, **k): s.c[mat] += 12
    def tube(s, mat, pts, *a, **k): s.c[mat] += 8 * (len(pts) - 1)
class B:
    def __init__(s): s.g = G(); s.notes = {}; s.S = None; s.hw = 3.5; s.c = {"railway": None}
    def ground(s, x, y): return 90.0 + 0.01 * (x - 4800)
    def road_dist(s, x, y): return 50.0
B_ = B()
tr = pyproj.Transformer.from_crs(4326, 32633, always_xy=True)
def to_local(lon, lat):
    x, y = tr.transform(np.asarray(lon), np.asarray(lat)); return np.asarray(x) - 689700, np.asarray(y) - 5220500
E = json.load(open("cache_ajka/osm_area.json"))["elements"]
PY.build(B_, E, to_local)
print(B_.notes); print(dict(B_.g.c), sum(B_.g.c.values()), "triangles")
print("trees cleared test:", PY.clear_mask([4820, 4700, 4850], [-1300, -1300, -1160]))
import ajka_landmarks as AL
print(AL.handles(-1000057), AL.handles(-1001778), AL.handles(276220372), AL.handles(12345))
# town_extras.power_lines with the substation pieces
import town_extras as TE
class B2(B):
    def __init__(s):
        super().__init__(); s.cx = np.array([0.0, 100.0]); s.cy = np.array([0.0, 0.0]); s.nx = np.array([0.0, 0.0]); s.ny = np.array([1.0, 1.0])
        s.c = {"has_ground": lambda a, b: 4400 < a < 5000 and -1600 < b < -1100}
    def nearest(s, x, y): return 0, 900.0
    def hw_at(s, i): return 3.5
    def off_asphalt(s, x, y, c=0.9): return x, y
B2_ = B2()
TE.power_lines(B2_, E, to_local)
print({k: v for k, v in B2_.notes.items() if k.startswith(("pylons", "hv_spans", "substation"))}, dict(B2_.g.c))
