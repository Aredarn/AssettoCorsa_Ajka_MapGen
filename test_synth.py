import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_track as bt
bt.OUT_DIR = os.path.join(bt.HERE, "out_test")

def route():
    t = np.linspace(0, 2*np.pi, 3000, endpoint=True)
    r = 4500 + 700*np.sin(5*t) + 300*np.sin(13*t)      # metres
    ex = r*np.cos(t)*1.3; ey = r*np.sin(t)
    lat = 47.28 + ey/111000.0
    lon = 17.80 + ex/(111000.0*np.cos(np.radians(47.28)))
    return np.c_[lon, lat]

class Dem:
    def sample(self, lon, lat):
        x = (lon-17.8)*76000; y = (lat-47.28)*111000
        return 400 + 120*np.sin(x/1800)*np.cos(y/1500) + 40*np.sin(x/330+y/410)
bt.build(route_provider=route, dem_provider=lambda *a: Dem(), export_fbx=True)
