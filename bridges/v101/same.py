import sys,mmap; sys.path[:0]=['bridges/v101']; import drawmerge as D
R=[]
for f in sys.argv[1:3]:
    h=open(f,"rb"); m=mmap.mmap(h.fileno(),0,access=mmap.ACCESS_READ); mats,kc,he,L=D.nodes(m); R.append(D.account(m,mats,L))
a,b=R; bad=[k for k in set(a[0])|set(b[0]) if a[0][k][1:]!=b[0][k][1:]]; print("materials that differ:",bad,"| collision the same:",a[1]==b[1],a[1][0])
