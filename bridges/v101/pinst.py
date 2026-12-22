"""pinst.py: read only. bridges_auto.pins again on the dumped inputs of the ring box (no loop road given)"""
import pickle, sys, numpy as np
sys.path[:0] = ['.']
import bridges_auto as BA
d = pickle.load(open("bridges/v101/bdump_ring.pkl", "rb"))
ld = d["loop_d"]; S = d["S"]
m, z = BA.pins(S, d["mask"], d["z"], rail=d["rail"], near_loop=None if ld is None else (lambda P: (None, ld)), hw=d["hw"])[:2]
for k in S["decks"]:
    if 984916363 in k["ids"]: print(np.round(k["z"], 1))
