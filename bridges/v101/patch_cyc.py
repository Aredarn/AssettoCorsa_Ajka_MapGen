s = open("bridges_auto.py", encoding="utf-8").read()
old = '''        drive = hw in ST.CLASS and not (hw == "service" and t.get("service") in ST.SERVICE_NO) and t.get("area") != "yes"
        if not (drive or rw in ("rail", "disused") or wa in ("river", "stream", "canal")):
            continue'''
new = '''        drive = hw in ST.CLASS and not (hw == "service" and t.get("service") in ST.SERVICE_NO) and t.get("area") != "yes"
        cyc = hw == "cycleway" or (hw == "path" and t.get("bicycle") == "designated")   # (v101: the network's cycle paths)
        if not (drive or cyc or rw in ("rail", "disused") or wa in ("river", "stream", "canal")):
            continue'''
assert s.count(old) == 1
s = s.replace(old, new)
old = '''            if _segx(P, Q):
                kinds.add("road" if t2.get("highway") else "rail" if t2.get("railway") else "water")
        if kinds & {"road", "rail"} or ("water" in kinds and L >= LONG):'''
new = '''            if _segx(P, Q):
                kinds.add(("path" if t2.get("highway") in ("cycleway", "path") else "road") if t2.get("highway") else
                          "rail" if t2.get("railway") else "water")
        # (v101: over a cycle path too - Veszprem's ring, road 8 over the Sed and the cycle path beside it)
        if kinds & {"road", "rail", "path"} or ("water" in kinds and L >= LONG):'''
assert s.count(old) == 1
s = s.replace(old, new)
open("bridges_auto.py", "w", encoding="utf-8").write(s)
print("ok")
