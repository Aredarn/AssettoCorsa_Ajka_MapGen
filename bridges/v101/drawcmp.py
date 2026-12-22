"""drawcmp.py <before> <after>: two onroad.py lists, spot by spot (what lies there, where, how much, how high), whatever their order"""
import sys,re,collections
R=[]
for f in sys.argv[1:3]:
    L=[]
    for q in open(f,encoding="utf-8"):
        m=re.match(r"^  (.+?)\s+\((-?[\d.]+), (-?[\d.]+)\)\s+(.*?) up\s+(IN THE LANE|at the edge)?",q)
        if m: L.append((m[1],m[2],m[3],m[4],m[5]))
    R.append(collections.Counter(L))
a,b=R; x,y=a-b,b-a
print("%d spots before, %d after, only before %d, only after %d"%(sum(a.values()),sum(b.values()),sum(x.values()),sum(y.values())))
for k in list(x)[:5]: print("  gone",k)
for k in list(y)[:5]: print("  new ",k)
sys.exit(1 if x or y else 0)
