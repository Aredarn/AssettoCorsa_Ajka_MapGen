import sys,collections,numpy as np; sys.path[:0]=['bridges']; import kn5r
B=(27500,-4500,35500,4800); C=collections.Counter(); D=collections.Counter()
for nm,mt,fl,A,F,lod,rend,bs in kn5r.meshes('out_merged/ajka_bakony_v102/veszprem_region_scenery.kn5'):
    if not len(F): continue
    t=kn5r.xyz(A)[np.asarray(F,np.int64)[:,0]]; m=(t[:,0]>B[0])&(t[:,0]<B[2])&(t[:,1]>B[1])&(t[:,1]<B[3]); g='tree' if mt.startswith('tree') else 'terrain' if mt.startswith('terrain') else 'road' if mt.startswith(('det_street','road_')) else 'rest'
    C[g]+=int(m.sum()); D[g]+=len(m)
for g in D: print('%-8s in town box %5.2f M of %5.2f M'%(g,C[g]/1e6,D[g]/1e6))
print('all %.2f of %.2f'%(sum(C.values())/1e6,sum(D.values())/1e6))
