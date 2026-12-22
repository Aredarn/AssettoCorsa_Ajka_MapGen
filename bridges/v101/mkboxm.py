s = open("bridges/v100b/box.py", encoding="utf-8").read()
s = s.replace('x0,y0,x1,y1=[float(v) for v in os.environ["BOX"].split(",")]; OUT', 'BX=[[float(v) for v in b.split(",")] for b in os.environ["BOX"].split(";")]; OUT')
a = s.index("ll=Transformer"); b = s.index("_l=BT.load_json")
s = s[:a] + '''_t=Transformer.from_crs(32633,4326,always_xy=True); LB=[]
for x0,y0,x1,y1 in BX:
    ll=_t.transform([689700+v for v in (x0-150,x1+150,x0-150,x1+150)],[5220500+v for v in (y0-150,y0-150,y1+150,y1+150)]); LB.append((min(ll[0]),max(ll[0]),min(ll[1]),max(ll[1])))
''' + s[b:]
o = '''            return min(q["lon"] for q in g)<a1 and max(q["lon"] for q in g)>a0 and min(q["lat"] for q in g)<b1 and max(q["lat"] for q in g)>b0'''
assert o in s
s = s.replace(o, '''            X=[q["lon"] for q in g]; Y=[q["lat"] for q in g]
            return any(min(X)<a1 and max(X)>a0 and min(Y)<b1 and max(Y)>b0 for a0,a1,b0,b1 in LB)''')
a = s.index("def reg("); b = s.index("BT.open_region=reg")
s = s[:a] + '''def reg(*a,**k):
    def ins(P):
        P=np.asarray(P,float).reshape(-1,2); m=np.zeros(len(P),bool)
        for x0,y0,x1,y1 in BX: m|=(P[:,0]>x0)&(P[:,0]<x1)&(P[:,1]>y0)&(P[:,1]<y1)
        return m
    B=np.array(BX); return dict(inside=ins,bbox=(B[:,0].min(),B[:,1].min(),B[:,2].max(),B[:,3].max()))
''' + s[b:]
open("bridges/v101/boxm.py", "w", encoding="utf-8").write(s)
t = open("bridges/v100b/box.sh", encoding="utf-8").read().replace("bridges/v100b/box.py", "bridges/v101/boxm.py")
open("bridges/v101/boxm.sh", "w", encoding="utf-8", newline="\n").write(t)
