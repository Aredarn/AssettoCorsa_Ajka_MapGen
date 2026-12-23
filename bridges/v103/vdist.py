"""vdist.py <kn5...>: where the vertices are: per material group and distance from the nearest drivable asphalt of the same file"""
import sys,mmap,collections,numpy as np; sys.path[:0]=['bridges/v101','bridges/v103']; import drawmerge as D
G=[('house',('det_bld','det_wall','det_roof','det_red','det_socle','det_white','det_brick')),('tree',('tree','crop','det_hedge')),('terrain',('terrain',)),('road',('det_street','road_','det_paint','det_kerb','det_edge','det_paver','det_asphalt'))]
for fn in sys.argv[1:]:
    f=open(fn,'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,head,L=D.nodes(m); c=25.; R=set(); T=collections.defaultdict(lambda:np.zeros(5))
    for s,e,nm,d in L:
        if d and mats[d[2][7]].startswith(('det_street','road_asphalt')):
            A=np.ndarray((d[2][5],11),'<f4',m,d[0]); R.update(map(tuple,np.unique(np.floor(A[:,[0,2]]/c).astype(int),axis=0).tolist()))
    # distance classes by growing the set of road cells
    def grow(S,n): return {(x+a,y+b) for x,y in S for a in range(-n,n+1) for b in range(-n,n+1)}
    S1=grow(R,2); S2=grow(S1,2) ; S3=grow(S2,6); key=lambda S:np.array(sorted((x+4000)*100003+(y+40000) for x,y in S)); K=[key(s) for s in (S1,S2,S3)]
    for s,e,nm,d in L:
        if not d: continue
        A=np.ndarray((d[2][5],11),'<f4',m,d[0]); q=np.floor(A[:,[0,2]].astype(float)/c).astype(np.int64); k=(q[:,0]+4000)*100003+q[:,1]+40000; w=np.full(len(k),3)
        for n in (2,1,0): i=np.clip(np.searchsorted(K[n],k),0,len(K[n])-1); w[K[n][i]==k]=n
        g=next((a for a,p in G if mats[d[2][7]].startswith(p)),'other'); g=g+(' (not drawn)' if not (d[2][15] and d[2][3]) else ''); T[g][:4]+=np.bincount(w,minlength=4); T[g][4]+=d[2][5]
    print(fn.split('/')[-1],'M vertices: within ~50 m, ~100 m, ~250 m of a road, farther | all'); 
    for g,v in sorted(T.items(),key=lambda t:-t[1][4]): print('   %-20s %6.2f %6.2f %6.2f %6.2f | %6.2f'%(g,*(v/1e6)))
