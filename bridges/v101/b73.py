"""b73.py: read only. What continues road 73's bridge over the ring at its south end (dump of bridges_auto.pins)"""
import pickle, sys, numpy as np
sys.path[:0] = ['.']
import bridges_auto as BA
d = pickle.load(open("bridges/v101/bdump_ring.pkl", "rb")); S = d["S"]; W = S["ways"]
off = np.cumsum([0] + [len(w["P"]) for w in W])
for n, w in enumerate(W):
    P = np.asarray(w["P"]); 
    if np.hypot(*(P - (31669, -2600)).T).min() < 60 or w["id"] in (1074785318, 857511880, 1074785316):
        m = d["mask"][off[n]:off[n+1]]; z = np.where(m, d["z"][off[n]:off[n+1]], np.asarray(w["z"]))
        print(n, w["id"], w["cls"], "ring" if w.get("ring") else "", "w %.1f" % w["w"], "prio", w["prio"], len(P), P[0].round(1), P[-1].round(1), "pinned %d/%d" % (m.sum(), len(m)), "z %.1f..%.1f" % (z[0], z[-1]), "minmax %.1f %.1f" % (z.min(), z.max()))
for k in S["decks"]:
    if 984916363 in k["ids"]: print(k["ids"], np.asarray(k["P"])[[0, -1]].round(1))
