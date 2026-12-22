import ast
f="bridges/v101/offroad.py"; s=open(f,encoding="utf-8").read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
r('''       "all":  every piece''','''       "curb": the kerb faces (meshes CURB_*) found on a side road's asphalt, in the whole region: the village pavements' kerb of the main road ran on,
               3-9 cm high, across the mouths of the side roads;
       "all":  every piece''')
r('''            if s[3] == "all": continue
''','''            if s[3] == "all": continue
            if s[3] == "curb":
                if L[i][2].startswith("CURB"): cut(i, t, k, X, F)
                continue
''')
r('''if s[3] == "cut" or (s[3]''','''if s[3] in ("cut", "curb") or (s[3]''')
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
