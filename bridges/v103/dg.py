import sys,mmap,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D
for fn in sys.argv[1:]:
    f=open(fn,'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,head,L=D.nodes(m); a=np.zeros((2,4)); R=[[],[]]
    for s,e,nm,d in L:
        if d and d[2][15] and d[2][3] and d[2][10]<=0 and mats[d[2][7]].startswith('terrain_'): k=int(nm[:1].isdigit()); a[k]+=(1,d[2][5]/1e6,d[2][6]/1e6,d[2][14]); R[k].append(d[2][14])
    print(fn.split('/')[-1],'joined: %d meshes %.2f M verts %.2f M tris'%tuple(a[0][:3]),'own collision: %d meshes %.2f M verts %.2f M tris'%tuple(a[1][:3]),'radius own',np.quantile(R[1],[.1,.5,.9,1]).round() if R[1] else '')
