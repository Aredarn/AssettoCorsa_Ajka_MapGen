p = "bridges/v100b/view.py"
s = open(p, encoding="utf-8").read()
a = 's=bpy.data.lights.new("s","SUN"); s.energy=3.5;'
assert s.count(a) == 1
s = s.replace(a, a + ' s.use_shadow=not os.environ.get("NOSHADOW");')
b = '    tx,al,sh=M[nm]; b=bpy.data.materials.new(nm);'
assert s.count(b) == 1
s = s.replace(b, '    tx,al,sh=M[nm]\n    if tx not in T and tx in POOL: m,T=POOL[tx]      # (v101: a kn5 without its shared textures: the one carrying them)\n    b=bpy.data.materials.new(nm);')
c = 'import glob\nfor fn in [os.path.basename(q) for q in sorted(glob.glob(D+"/*scenery.kn5"))]:\n    m,T,M=head(D+"/"+fn); G={}; trees=0'
assert s.count(c) == 1
s = s.replace(c, 'import glob\nPOOL={}\nfor q in sorted(glob.glob(D+"/*.kn5")):\n    m_,T_,_=head(q)\n    for k_ in T_: POOL.setdefault(k_,(m_,T_))\nfor fn in [os.path.basename(q) for q in sorted(glob.glob(D+"/*scenery.kn5"))]:\n    m,T,M=head(D+"/"+fn); G={}; trees=0')
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
