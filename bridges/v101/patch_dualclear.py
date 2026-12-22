s = open("dual.py", encoding="utf-8").read()
old = '''                _C.append(dict(P=P, n=_normal(P), L=_arc(P), sep=np.array(c["sep"]), z=np.array(c["z"]),
                               ways={int(k): float(v) for k, v in c["ways"].items()}, meet=c["meet"]))
    return _C'''
new = '''                _C.append(dict(P=P, n=_normal(P), L=_arc(P), sep=np.array(c["sep"]), z=np.array(c["z"]),
                               ways={int(k): float(v) for k, v in c["ways"].items()}, meet=c["meet"]))
        # v101: a road under a dual carriageway's bridge needs it this much higher than the elevation model has it
        # (cache_shared/dual_clear.json: corridor, arc s, dz, half length r; a smooth hump, the same in every region)
        fc = os.path.join(os.path.dirname(FILE), "dual_clear.json")
        if os.path.exists(fc):
            for b in json.load(open(fc, encoding="utf-8")):
                c = _C[int(b["corridor"])]
                t = np.clip(1.0 - np.abs(c["L"] - float(b["s"])) / float(b["r"]), 0.0, 1.0)
                c["z"] = c["z"] + float(b["dz"]) * t * t * (3 - 2 * t)
    return _C'''
assert s.count(old) == 1
s = s.replace(old, new)
open("dual.py", "w", encoding="utf-8").write(s)

s = open("bridges_auto.py", encoding="utf-8").read()
old = '''        if d.get("z_fixed") is not None:               # a deck of a dual carriageway: on that road's own height line
            zd[k] = {q: float(v) for q, v in enumerate(d["z_fixed"])}
            done.add(k)
            continue'''
new = '''        if d.get("z_fixed") is not None:               # a deck of a dual carriageway: on that road's own height line
            zd[k] = {q: float(v) for q, v in enumerate(d["z_fixed"])}
            done.add(k)
            if loop is not None:                       # (v101: said if the loop road under it has too little room)
                Pk = np.asarray(d["P"], float)
                Lk = _arc(Pk)
                for sc, zu, h in under_loop(Pk, Lk, loop, hw):
                    zz = float(np.interp(sc, Lk, d["z_fixed"]))
                    log("bridge %s (dual) over the loop road: %.2f m over it (a deck needs %.2f; cache_shared/dual_clear.json)" % (
                        d["ids"], zz - zu, CLEAR_ROAD + THICK))
            continue'''
assert s.count(old) == 1
s = s.replace(old, new)
old = '''                    txt.append("the loop road at %.1f m" % zu)
                    zf = decks[kd].get("z_fixed")
                    if zf is not None:                 # (a dual carriageway's own height line: said if it is too low)
                        L_ = _arc(np.asarray(decks[kd]["P"], float))
                        zz = float(np.interp(sc - s[ii].min(), L_, zf))
                        if zz < zu + CLEAR_ROAD + THICK - 0.3:
                            log("bridge %s: its dual height line is %.1f m over the loop road under it (wants %.1f)" % (
                                decks[kd]["ids"], zz - zu, CLEAR_ROAD + THICK))'''
new = '''                    txt.append("the loop road at %.1f m" % zu)'''
assert s.count(old) == 1
s = s.replace(old, new)
open("bridges_auto.py", "w", encoding="utf-8").write(s)
print("ok")
