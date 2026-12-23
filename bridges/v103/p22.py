def edit(f,pairs):
    s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
    for a,b in pairs:
        a,b=a.replace("\n",nl),b.replace("\n",nl); assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
edit("paint_plan.py",[('''            if ks:
                d = np.hypot''','''            if ks and out[n] < 2:                      # (a road of up to three digits has its lines; the photos near it may be a side road's)
                d = np.hypot''')])
edit("build_track.py",[('''def _join_ways(data, name):
    if not name.endswith(".json") or not isinstance(data, dict) or not data.get("elements"):
        return data
''','''# nodes moved a few metres east / north, by way and node number (v103: the lane past the MOL shop in Veszprem ran under the shop's corner)
MOVE_NODES = {734172261: {-1: (2.0, -4.5)}, 734172262: {0: (2.0, -4.5), 1: (2.0, -5.5), 2: (0.0, -4.0)}}


def _join_ways(data, name):
    if not name.endswith(".json") or not isinstance(data, dict) or not data.get("elements"):
        return data
    for e in data["elements"]:
        if e.get("type") == "way" and e.get("id") in MOVE_NODES and e.get("geometry") and not e.get("moved_"):
            e["geometry"] = [dict(p) if p else p for p in e["geometry"]]
            for k_, (dx_, dy_) in MOVE_NODES[e["id"]].items():
                if len(e["geometry"]) > (k_ if k_ >= 0 else -k_ - 1) and e["geometry"][k_]:
                    e["geometry"][k_]["lon"] += dx_ / 75800.0
                    e["geometry"][k_]["lat"] += dy_ / 111200.0
            e["moved_"] = True
''')])
