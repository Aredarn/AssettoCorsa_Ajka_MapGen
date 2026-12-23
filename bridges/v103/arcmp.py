"""the arena box: triangles and size against v102's Veszprem in the same boxes, for an estimate of the whole town"""
import sys,mmap,collections,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D
B=[(32350,-450,33650,1350),(31200,500,31900,1100)]
for fn in ('out_merged/ajka_bakony_v102/veszprem_region_scenery.kn5','out_boxtest/vc_arena/ac_track/veszprem_region_scenery.kn5'):
    f=open(fn,'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,h_,L=D.nodes(m); C=[collections.Counter(),collections.Counter()]
    for s,e,nm,d in L:
        if not d: continue
        A=np.ndarray((d[2][5],11),'<f4',m,d[0]); x,y=A[:,0],-A[:,2]; mt=mats[d[2][7]]; g='house' if mt.startswith(('det_bld','det_wall','det_roof','det_red','det_socle')) else 'tree' if mt.startswith('tree') else 'ground' if mt.startswith('terrain') else 'road' if mt.startswith(('det_street','road_','det_paint','det_kerb','det_edge')) else 'other'
        for k,b in enumerate(B): C[k][g]+=int(((x>b[0])&(x<b[2])&(y>b[1])&(y<b[3])).sum())
    print(fn.split('/')[1]); [print('   box',k,{a:round(v/1e6,3) for a,v in c.items()},'all %.2f M points'%(sum(c.values())/1e6)) for k,c in enumerate(C)]
