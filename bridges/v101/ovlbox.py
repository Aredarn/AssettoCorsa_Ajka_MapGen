import sys
x0,y0,x1,y1=map(float,sys.argv[1].split(","))
for f in sys.argv[2:]:
    sec=None; c={}
    for ln in open(f,encoding="utf-8"):
        if ln.startswith("=="): sec=ln.split()[1]; c.setdefault(sec,0); continue
        p=ln.split()
        if len(p)>=2:
            try: x,y=float(p[0]),float(p[1])
            except: continue
            if x0<=x<=x1 and y0<=y<=y1: c[sec]+=1
    print(f, c)
