import sys,numpy as np; sys.path[:0]=['.']; import seam_fit as SF
f=sys.argv[1]; x,y,R=map(float,sys.argv[2:5]); pre=sys.argv[5]
for nm,mt,get,(bx,by,br) in SF.kn5_meshes(f):
    if not nm.startswith(pre) or np.hypot(bx-x,by-y)>br+R: continue
    V,F=get(); t=V[F]; c=t.mean(1); m=np.hypot(c[:,0]-x,c[:,1]-y)<R
    if m.any():
        print(nm,mt,len(F),'tri, whole mesh box',V.min(0).round(1),V.max(0).round(1))
        for q in t[m][:60]:
            n=np.cross(q[1]-q[0],q[2]-q[0]); print('  ',' '.join('(%.1f %.1f %.2f)'%tuple(p-[x,y,0]) for p in q),'slope %.2f area %.1f'%(np.hypot(*n[:2])/max(abs(n[2]),1e-9),abs(n[2])/2))
