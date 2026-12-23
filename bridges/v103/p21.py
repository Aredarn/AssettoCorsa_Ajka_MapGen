def edit(f,pairs):
    s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
    for a,b in pairs:
        a,b=a.replace("\n",nl),b.replace("\n",nl); assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
edit("paint_plan.py",[('''        if w["cls"].endswith("_link") and v:
            v = 2
''','''        if w["cls"].endswith("_link") and v:
            v = 2
    c = w["cls"].replace("_link", "")
    n = max(int(w.get("lanes_t") or 0), int(w.get("lanes") or 0))
    if n >= 3 or c in ("motorway", "trunk", "primary"):    # (8229 past the arena, four lanes, new: its photos are from before the paint)
        v = 2
    elif c == "secondary" and n == 2 and str(w.get("smooth") or "") in ("excellent", "good"):
        v = max(v, 1)
''')])
