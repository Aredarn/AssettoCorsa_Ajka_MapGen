"""meshes per view from finished kn5s, by kind: views.py folder -> camera every ~1.5 km on the AI lines, 80 degrees wide, draw distances as in the game"""
import sys,re,glob,struct,collections,numpy as np; sys.path[:0]=['.','bridges']
import kn5r
S=sys.argv[1]; C=[];K=[];R=[]
for f in sorted(glob.glob(S+"/*scenery.kn5"))+sorted(glob.glob(S+"/far_*.kn5")):      # (v101: the far land counts too)
    for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
        if not rend or mt=="tree_collision": continue
        k=re.match(r"^\d*([A-Za-z]+)",nm)[1]; K.append((k if k in("ROAD","GRASS","TREE","TREEF","PLANT","TERRAIN") else "other",mt)); C.append((bs[0],-bs[2],bs[3],lod[1] or 1e9,len(I),fl[0] if len(fl) else 0))
C=np.array(C); print("meshes",len(C),"materials",len(set(m for _,m in K)),"flags",collections.Counter(C[:,5].tolist()))
cams=[]
seen=set()
for a in sorted(glob.glob(S+"/*/ai/fast_lane.ai")):
    b=open(a,'rb').read(); n=struct.unpack_from('<i',b,4)[0]; P=np.frombuffer(b,'<f4',n*5,16).reshape(n,5); x,y=P[:,0],-P[:,2]; s=np.r_[0,np.cumsum(np.hypot(np.diff(x),np.diff(y)))]
    for d in np.arange(0,s[-1]-30,1500):
        i=np.searchsorted(s,d); j=min(np.searchsorted(s,d+15),n-1); c=(round(x[i]/400),round(y[i]/400))
        if c in seen or i==j: continue
        seen.add(c); t=np.array([x[j]-x[i],y[j]-y[i]]); cams.append((x[i],y[i],*(t/np.hypot(*t))))
kinds=[a if a!="other" else m for a,m in K]; U=sorted(set(kinds)); ix=np.array([U.index(k) for k in kinds]); T=np.zeros((len(cams),len(U))); N=T.copy(); near=np.zeros(len(cams))
h=np.tan(np.radians(40)); q=np.hypot(h,1)
for c,(x,y,dx,dy) in enumerate(cams):
    ex,ey=C[:,0]-x,C[:,1]-y; f=ex*dx+ey*dy; l=abs(ex*dy-ey*dx); d=np.hypot(ex,ey)
    v=(f>-C[:,2])&((l-f*h)/q<C[:,2])&(d<C[:,3]); N[c]=np.bincount(ix[v],minlength=len(U)); T[c]=np.bincount(ix[v],weights=C[v,4],minlength=len(U)); near[c]=(v&(d<300)).sum()
t=N.sum(1); print("views",len(cams),"meshes mean %.0f median %.0f 90%% %.0f max %.0f | triangles mean %.2f M | within 300 m mean %.0f"%(t.mean(),np.median(t),np.quantile(t,.9),t.max(),T.sum(1).mean()/1e6,near.mean()))
w=np.argsort(-t)[:6]; print("heaviest",[(int(cams[i][0]),int(cams[i][1]),int(t[i])) for i in w])
for k in np.argsort(-N.mean(0))[:32]: print("%-24s %6.0f meshes  %5.0f k tris"%(U[k],N[:,k].mean(),T[:,k].mean()/1e3))
