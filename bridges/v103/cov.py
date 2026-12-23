"""km of roads per class with enough photo sequences for a measured height line (>=2 in 40 m), all regions"""
import sys,json,collections,numpy as np; sys.path[:0]=['bridges/v102','bridges','bridges/v103']; from lidprof import *; from gpsprof import photos
P,A,Q,T=photos(); u,qi=np.unique(Q,return_inverse=True); print(len(P),'photos',len(u),'sequences')
cell={}
key=lambda X:(np.floor(X[:,0]/20).astype(np.int64)+100000)*1000003+np.floor(X[:,1]/20).astype(np.int64)+100000
kp=key(P); o=np.lexsort((qi,kp)); kk=np.c_[kp[o],qi[o]]; kk=kk[np.r_[True,(np.diff(kk,axis=0)!=0).any(1)]]; ks,idx=np.unique(kk[:,0],return_index=True); idx=np.r_[idx,len(kk)]
seqs=lambda k:(set(kk[idx[i]:idx[i+1],1]) if (i:=np.searchsorted(ks,k))<len(ks) and ks[i]==k else set())
W={}
for k in ('ajka','ajka_ext','bakony2','papa','veszprem'): 
    for i,v in osm('cache_%s/osm_area.json'%k).items(): W.setdefault(i,v)
C=collections.defaultdict(lambda:[0,0,0])
for i,(t,R) in W.items():
    c=t['highway'].replace('_link','')
    if c not in ('primary','secondary','tertiary','unclassified','residential'): continue
    s,q=along(R,20.) if len(R)>1 else (None,None)
    if q is None or not len(q): continue
    m=[len(set().union(*(seqs(int(key(np.array([[x+a,y+b]]))[0])) for a in (-20,0,20) for b in (-20,0,20)))) for x,y in q]; m=np.array(m); L=len(q)*.02
    C[c][0]+=L; C[c][1]+=(m>=2).sum()*.02; C[c][2]+=(m>=4).sum()*.02
for c,v in C.items(): print('%-14s %6.0f km in our OSM files, %5.0f km with 2+ sequences, %5.0f with 4+'%(c,*v))
for k in ('ajka','ajka_ext','bakony2','papa','veszprem'):
    for f in ('','_visual'):
        try: d=json.load(open('cache_%s/mly_open_guardrails%s.json'%(k,f)))
        except FileNotFoundError: continue
        print(k,f,len(d),'runs, %.1f km'%(sum(r.get('len',0) for r in d)/1000),'2+ photos:',sum(r.get('n_photos',0)>=2 for r in d))
