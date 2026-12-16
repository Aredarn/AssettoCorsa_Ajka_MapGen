"""the gaps holes.py lists between two regions, tested against the ground of ALL regions, the distant terrain included
python papa_gaps.py out.json holes1.json[,holes2.json] kn5..."""
import sys,re,json,numpy as np; sys.path[:0]=['.','bridges']
import seam_fit as SF
L=[o for f in sys.argv[2].split(',') for o in json.load(open(f))]
n=[0]*len(L); near=[set() for _ in L]; far=[set() for _ in L]
for F in sys.argv[3:]:
    for nm,mt,get,_ in SF.kn5_meshes(F):
        if not(mt.startswith("terrain") or re.match(r"^\d+ROAD",nm)): continue
        V,f=get(); T=V[f]; lo=T[:,:,:2].min(1); hi=T[:,:,:2].max(1)
        for i,(a,x,y,w,h) in enumerate(L):
            k=(hi[:,0]>=x-w/2)&(lo[:,0]<=x+w/2)&(hi[:,1]>=y-h/2)&(lo[:,1]<=y+h/2)
            if not k.any(): continue
            P=SF._sample(T[k],.5); P=P[(abs(P[:,0]-x)<=w/2)&(abs(P[:,1]-y)<=h/2)]
            (far if "FAR" in nm else near)[i].update(map(tuple,np.unique(np.floor(P[:,:2]).astype(int),axis=0).tolist()))
out=[]
for (a,x,y,w,h),N,R in zip(L,near,far):
    box={(i,j) for i in range(int(x-w/2),int(x+w/2)) for j in range(int(y-h/2),int(y+h/2))}
    e=box-N; b=e-R; out.append(dict(area=a,x=round(x,1),y=round(y,1),w=w,h=h,no_near=len(e),no_ground=len(b)))
    print(out[-1],flush=True)
json.dump(out,open(sys.argv[1],'w'))
