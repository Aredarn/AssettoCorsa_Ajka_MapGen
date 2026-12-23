"""r8.py <ref> <x0,y0,x1,y1> <out.npz> [ds]: every way with that ref in the box, strung along its main direction: built height (all region kn5s of v102), LiDAR ground"""
import sys,json,glob,numpy as np; sys.path[:0]=['bridges/v102','bridges']; from lidprof import *; import kn5r
from prof import roadz
def ways(ref,box,files=('cache_ajka/osm_area.json','cache_bakony2/osm_area.json','cache_papa/osm_area.json','cache_ajka_ext/osm_area.json','cache_veszprem/osm_area.json')):
    W={}
    for f in files:
        try: w=osm(f)
        except FileNotFoundError: continue
        for i,(t,P) in w.items():
            if ref in (t.get('ref') or '').split(';') and i not in W and P[:,0].max()>box[0] and P[:,0].min()<box[2] and P[:,1].max()>box[1] and P[:,1].min()<box[3]: W[i]=(t,P)
    return W
if __name__=="__main__":
    box=[float(v) for v in sys.argv[2].split(',')]; ds=float(sys.argv[4]) if len(sys.argv)>4 else 10.
    W=ways(sys.argv[1],box); print(len(W),'ways', sum(np.hypot(*np.diff(P,axis=0).T).sum() for t,P in W.values())/1000,'km')
    I,S,Q=[],[],[]
    for i,(t,P) in W.items():
        s,q=along(P,ds); I.append(np.full(len(s),i)); S.append(s); Q.append(q)
    I,S,Q=np.concatenate(I),np.concatenate(S),np.vstack(Q); L=lidar(Q); Z=np.full(len(Q),np.nan)
    for k in ('ajka_devecser','ajka_ext','bakony_region','papa_region','veszprem_region'):
        z=roadz('out_merged/ajka_bakony_v102/%s_scenery.kn5'%k,Q); Z=np.where(np.isnan(Z),z,Z); print(k,int((~np.isnan(z)).sum()))
    np.savez(sys.argv[3],I=I,S=S,Q=Q,L=L,Z=Z)
