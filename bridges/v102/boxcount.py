"""boxcount.py "x0,y0,x1,y1;..." a.txt b.txt ...: spots of an onroad list per kind inside the boxes"""
import sys,re,collections
B=[tuple(float(v) for v in b.split(',')) for b in sys.argv[1].split(';')]
for f in sys.argv[2:]:
    n,a=collections.Counter(),collections.Counter()
    for l in open(f,encoding='utf-8'):
        m=re.match(r'\s+(.+?)\s+\(([-\d.]+), ([-\d.]+)\).*?([\d.]+) m2',l)
        if m and any(p<float(m[2])<r and q<float(m[3])<s for p,q,r,s in B): k=m[1].strip()+(' IN LANE' if 'IN THE LANE' in l else ''); n[k]+=1; a[k]+=float(m[4])
    print(f); [print('   %-50s %4d  %.1f m2'%(k,n[k],a[k])) for k in sorted(n)]
