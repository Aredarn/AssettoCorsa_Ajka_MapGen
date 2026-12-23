"""drawn asphalt that stands up like a heap: triangles of the flat materials (not under 0.05 m2) steeper than <s>, in 3 m groups. steep_asph.py kn5 out.txt [x y R]"""
import sys,numpy as np; sys.path[:0]=['.']; import seam_fit as SF
f,out=sys.argv[1:3]; box=[float(v) for v in sys.argv[3:6]] or None; G={}
for nm,mt,get,(bx,by,br) in SF.kn5_meshes(f):
    if not mt.startswith(('det_asphalt','det_street','det_pav','det_side','det_walk','road_asph','det_kerb','det_cobble','det_concrete')) : continue
    if box and np.hypot(bx-box[0],by-box[1])>br+box[2]: continue
    V,F=get(); t=V[F]; n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); A=np.linalg.norm(n,axis=1)/2; h=np.hypot(n[:,0],n[:,1])/2; v=abs(n[:,2])/2
    c=t.mean(1); m=(v>0.25)&(h>0.45*v)&(np.ptp(t[:,:,2],axis=1)>0.35)
    if box: m&=np.hypot(c[:,0]-box[0],c[:,1]-box[1])<box[2]
    for p,a,s in zip(c[m],v[m],(h/np.maximum(v,1e-9))[m]):
        k=(int(p[0]//4),int(p[1]//4)); g=G.setdefault(k,[0,0,0,p,set()]); g[0]+=1; g[1]+=a; g[2]=max(g[2],s); g[4].add(mt)
R=sorted(G.values(),key=lambda g:-g[1]); open(out,'w').write('\n'.join('(%.0f, %.0f, %.1f) %d triangles %.1f m2 slope up to %.2f %s'%(*g[3],g[0],g[1],g[2],','.join(sorted(g[4]))) for g in R))
print(f.split('/')[-1],len(R),'groups, %.0f m2'%sum(g[1] for g in R)); print(open(out).read()[:1500])
