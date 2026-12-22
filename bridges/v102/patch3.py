import ast
def rep(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:100]); s = s.replace(a, b)
    ast.parse(s); open(f, "w", encoding="utf-8", newline="\n").write(s); print("ok", f)
rep("traffic_csp.py", [('''    used = set()
    out = []

    def walk(n, rev):''', '''    used = {n for n, w in enumerate(ways) if w.get("aux")}      # (v102: a turning lane beside a dual carriageway is no road of its own)
    out = []

    def walk(n, rev):''')])
rep("dual.py", [('''    O = [np.asarray(w["P"], float) for w in S["ways"] if not w.get("dual") and len(w["P"]) and
''', '''    O = [np.asarray(w["P"], float) for w in S["ways"] if not w.get("dual") and not w.get("aux") and len(w["P"]) and
''')])
rep("city.py", [('''        if w.get("ring") or len(w["P"]) < 4:
            continue
        g0 = int(X.off[n])
''', '''        if w.get("ring") or len(w["P"]) < 4 or w.get("aux"):
            continue
        g0 = int(X.off[n])
''')])
rep("streets.py", [('''lanes_b=_int(t.get("lanes:backward")),
''', '''lanes_b=_int(t.get("lanes:backward")), vmax=_int(t.get("maxspeed")),
''')])
