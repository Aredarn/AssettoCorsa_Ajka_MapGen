s=open("junctions.py",encoding="utf-8").read()
old='''            j = int(np.argmin(dn))
            if dn[j] > 7.0 or w["cls"] == "cycleway":
                continue
            Rj = max(Rj, w["w"] / 2 + 4.0 + rc)'''
new='''            j = int(np.argmin(dn))
            if w["cls"] == "cycleway":
                continue
            # (Ajka (4825, -265): one node in the middle of a junction with islands - its one-way arms and the slip
            # roads that end at it pass 10-20 m off the node)
            if dn[j] > 7.0 and not (dn[j] <= 20.0 + rc and (w.get("oneway") or j in (0, len(w["P"]) - 1))):
                continue
            Rj = max(Rj, w["w"] / 2 + 4.0 + rc)'''
assert s.count(old)==1
s=s.replace(old,new)
open("junctions.py","w",encoding="utf-8").write(s); print("ok")
