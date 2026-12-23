import sys,mmap,re; sys.path[:0]=['bridges/v101']; import drawmerge as D
for fn in sys.argv[1:]:
    f=open(fn,'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,h_,L=D.nodes(m); a=[(d[2][6],d[2][14]) for s,e,n,d in L if d and re.match(r'\d\dGRASS[7-9]\d\d$',n) and d[2][15]]; b=[(d[2][6]) for s,e,n,d in L if d and n[:2].isdigit() and 'GRASS' in n and d[2][15]]
    print(fn.split('/')[-1],'patch pieces',len(a),'triangles',sum(q[0] for q in a),'radius max',max([q[1] for q in a] or [0]),'| all GRASS pieces drawn',len(b),sum(b))
