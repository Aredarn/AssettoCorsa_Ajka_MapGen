import ast,json
f="bridges/v101/offroad.py"; s=open(f,encoding="utf-8").read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
r('''       "all":  every piece''','''       "cars": the parked cars whose middle is within the radius go, nothing else;
       "all":  every piece''')
r('if s[3] in ("move", "all"): continue','if s[3] in ("move", "all", "cars"): continue')
r('''                if s[3] == "move":''','''                if s[3] == "cars":
                    if mt.startswith("det_car") and np.hypot(*((lo + hi)[:2] / 2 - Q[k])) < s[2] and size < 6: cut(i, tt, k, X, F)
                elif s[3] == "move":''')
# graves: the slab found and its own headstone, not the row beside it (their boxes overlap, they lie askew)
r('''                if any((q[2] < b + 0.12).all() and (q[3] > a - 0.12).all() for a, b in anchor[k]):''','''                stone = mats[L[q[0]][3][2][7]].startswith(("det_stone", "det_concrete")) and np.hypot(*(q[3] - q[2])[:2]) < 3.4 and (q[3] - q[2])[2] < 2
                if stone and not (np.hypot(*(q[3] - q[2])[:2]) < 1.2 and any(np.hypot(*((q[2] + q[3] - a - b)[:2] / 2)) < 1.3 and np.hypot(*(b - a)[:2]) > 1.5 for a, b in anchor[k])): continue
                if any((q[2] < b + 0.12).all() and (q[3] > a - 0.12).all() for a, b in anchor[k]):''')
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s)
g="bridges/v101/offroad_spots.json"; J=json.load(open(g,encoding="utf-8")); A=J["ajka"]
J["ajka"]=[q for q in A if q[4]!="barrier end in the lane"]
for q in J["ajka"]:
    if q[3]=="all": q[3]="cars"
    if q[:2]==[4199.6,-776.2]: q[2],q[3]=6.0,"cut"
for q in J["veszprem"]:
    if q[:2] in ([29183.8,1329.7],[32669.2,330.5]): q[2],q[3]=6.0,"cut"
open(g,"w",encoding="utf-8").write("{\n"+",\n".join(json.dumps(k)+": [\n "+",\n ".join(json.dumps(q) for q in v)+"\n]" for k,v in J.items())+"\n}\n"); print("ok")
