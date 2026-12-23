"""for checking only (not a track asset): the built road's outline over the aerial photo: aerchk.py out.png region x y R kn5dir[,kn5dir]"""
import sys,numpy as np,pyproj; sys.path[:0]=['.','bridges','bridges/v103']; import aerial, kn5r, glob
from PIL import Image, ImageDraw
out,reg,x,y,R,ds=sys.argv[1],sys.argv[2],*map(float,sys.argv[3:6]),sys.argv[6].split(',')
T=pyproj.Transformer.from_crs(32633,4326,always_xy=True); A=aerial.Aerial(lambda X,Y:T.transform(np.asarray(X)+689700,np.asarray(Y)+5220500),'cache_'+reg); im,px=A.patch(x-R,y-R,x+R,y+R); I=Image.fromarray(im).convert('RGB'); D=ImageDraw.Draw(I)
for d,col in zip(ds,('red','cyan')):
    E={}
    for f in glob.glob(d+'/*scenery.kn5'):
        for nm,mt,fl,V,F,lod,rend,bs in kn5r.meshes(f):
            if not rend or not mt.startswith(('road_asphalt','det_street')) or 'side' in mt or np.hypot(bs[0]-x,-bs[2]-y)>bs[3]+R*1.5: continue
            X=kn5r.xyz(V); t=X[np.asarray(F,int)]; 
            for q in t[(np.abs(t[:,:,0]-x).min(1)<R)&(np.abs(t[:,:,1]-y).min(1)<R)]:
                k=[tuple(np.round(p[:2],2)) for p in q]
                for a,b in ((0,1),(1,2),(2,0)): e=(min(k[a],k[b]),max(k[a],k[b])); E[e]=E.get(e,0)+1
    for (a,b),n in E.items():
        if n==1:
            c,r=px(np.array([a[0],b[0]]),np.array([a[1],b[1]])); D.line([(c[0],r[0]),(c[1],r[1])],fill=col,width=2)
I=I.resize((900,int(900*I.height/I.width))); I.save(out); print(I.size)
