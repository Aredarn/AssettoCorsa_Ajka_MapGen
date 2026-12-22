"""prof.py <kn5> <out.png> <title> <ds> id,id,...: built road height, LiDAR ground and built grade along a chain of OSM ways; prints a table"""
import sys; sys.path[:0]=['bridges/v102','bridges']; from lidprof import *; import kn5r
def roadz(kn5,S,r=2.5):
    """drawn road surface height at points S (n,2): the triangle under it (highest first), nan if none"""
    Z=[[] for _ in S]; S=np.asarray(S)
    for nm,mt,fl,A,F,lod,rend,bs in kn5r.meshes(kn5):
        if not len(F) or not mt.startswith(('road_asphalt','det_street')): continue
        d=np.hypot(S[:,0]-bs[0],S[:,1]+bs[2])<bs[3]+3
        if not d.any(): continue
        T=kn5r.xyz(A)[np.asarray(F,np.int64)]; lo,hi=T[:,:,:2].min(1),T[:,:,:2].max(1)
        for k in np.nonzero(d)[0]:
            q=S[k]; m=np.nonzero(((lo<=q)&(hi>=q)).all(1))[0]
            for t in T[m]:
                b,c=t[1]-t[0],t[2]-t[0]; den=b[0]*c[1]-c[0]*b[1]
                if abs(den)<1e-9: continue
                p=q-t[0,:2]; u=(p[0]*c[1]-c[0]*p[1])/den; v=(b[0]*p[1]-p[0]*b[1])/den
                if u>=-1e-6 and v>=-1e-6 and u+v<=1+1e-6: Z[k].append(t[0,2]+u*b[2]+v*c[2])
    return np.array([max(z) if z else np.nan for z in Z])
if __name__=="__main__":
    W=osm(); ids=[int(a) for a in sys.argv[5].split(',')]; P=chain(W,ids); ds=float(sys.argv[4]); s,Q=along(P,ds); L=lidar(Q); Z=roadz(sys.argv[1],Q)
    g=np.gradient(Z,s)*100
    for a,q,l,z,gg in zip(s,Q,L,Z,g): print("%5.0f (%.0f,%.0f) lidar %7.2f built %7.2f diff %+6.2f grade %+5.1f"%(a,*q,l,z,z-l,gg))
