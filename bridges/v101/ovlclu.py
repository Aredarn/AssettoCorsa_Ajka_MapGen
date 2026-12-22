import sys,collections,numpy as np
f,sec=sys.argv[1],sys.argv[2]
L=open(f).read().split("\n"); on=False; P=[]
for l in L:
    if l.startswith("=="): on=(l.split()[1]==sec); continue
    if on and l.strip():
        a=l.split(); P.append((float(a[0]),float(a[1])," ".join(a[2:])))
c=collections.Counter((int(x//250),int(y//250)) for x,y,_ in P)
print(len(P))
for (i,j),n in c.most_common(12):
    m=[p for p in P if int(p[0]//250)==i and int(p[1]//250)==j]
    print(n,(i*250,j*250),collections.Counter(p[2] for p in m).most_common(3), m[0][:2])
