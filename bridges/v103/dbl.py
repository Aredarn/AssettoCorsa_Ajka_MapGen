"""where a main road's photo height was counted twice beside the loop road (mainroads.py before 2026-12-23 09:20): ways whose correction * blend weight near the loop is more than 0.4 m, off the loop itself"""
import json,sys,numpy as np; sys.path[:0]=['.','vendor']; import pyproj, road_heights as RH
T=pyproj.Transformer.from_crs(4326,32633,always_xy=True); W=RH._load(); HW=3.75
for r in ('ajka','ajka_ext','bakony2','papa','veszprem'):
    g=np.array(json.load(open('cache_%s/route.json'%r))); X,Y=T.transform(g[:,0],g[:,1]); L=np.c_[X-689700,Y-5220500]
    ids={e['id']:e.get('tags') or {} for e in json.load(open('cache_%s/osm_area.json'%r,encoding='utf8'))['elements'] if e['type']=='way' and 'highway' in (e.get('tags') or {})}
    a,b=L[:-1],L[1:]; d=b-a; l2=np.maximum((d**2).sum(1),1e-9); out=[]
    for i,q in W.items():
        if i not in ids: continue
        q=np.asarray(q); m=(np.abs(q[:,2])>0.4)
        if not m.any(): continue
        near=((a>q[:,:2].min(0)-600)&(a<q[:,:2].max(0)+600)).all(1)
        if not near.any(): continue
        D=[]
        for p in q[:,:2]:
            t=np.clip(((p-a[near])*d[near]).sum(1)/l2[near],0,1); D.append(np.hypot(*(a[near]+d[near]*t[:,None]-p).T).min())
        D=np.array(D); t=np.clip((D-HW)/32,0,1); e=q[:,2]*(1-t*t*(3-2*t))
        if np.median(D)<2.0: continue
        k=int(np.abs(e).argmax())
        if abs(e[k])>0.4: out.append((abs(e[k]),i,ids[i].get('highway'),ids[i].get('ref',''),ids[i].get('name',''),'(%d, %d)'%tuple(q[k,:2]),'%.1f m too much, %.0f m from the loop'%(e[k],D[k])))
    print('==',r,len(out))
    for o in sorted(out,reverse=True): print('  ',*o[1:])
