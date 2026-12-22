"""nsq.py: why is the border zone so big? squares (40 m) of veszprem's ground near each other region's ground, by mesh name kind"""
import sys,numpy as np; sys.path[:0]=['.']
import seam_fit as SF, seam_fill as SL, re
W='out_merged/ajka_bakony_v102/'; r=sys.argv[1]
def sq(p):
    d={}
    for nm,mt,get,_ in SF.kn5_meshes(p):
        if SL._ground(nm,mt):
            V,f=get(); d.setdefault(re.sub(r'\d+','#',nm)[:18]+'|'+mt,[]).append(SL._sq(np.unique(SL._cells(V[f].reshape(-1,3)))))
    return {k:np.unique(np.concatenate(v)) for k,v in d.items()}
D=sq(W+r+'_scenery.kn5'); np.savez('bridges/v102/nsq_%s.npz'%r,**{k.replace('|','__').replace('/','_'):v for k,v in D.items()})
print(r,{k:len(v) for k,v in D.items()})
