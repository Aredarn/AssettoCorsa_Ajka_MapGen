"""profpic.py out.png title kn5_old kn5_new id,id,... [ds] [x:y:label ...]: height profile before / after along a chain of OSM ways"""
import sys; sys.path[:0]=['bridges/v102','bridges']; from lidprof import *; import prof
from PIL import Image,ImageDraw,ImageFont
out,title,ko,kn=sys.argv[1:5]; ids=[int(a) for a in sys.argv[5].split(',')]; ds=float(sys.argv[6]) if len(sys.argv)>6 else 5.0
W=osm(); s,Q=along(chain(W,ids),ds); Z=[prof.roadz(k,Q)-0 for k in (ko,kn)]; L=lidar(Q)
E=1300; H=560; f=lambda n: ImageFont.truetype('C:/Windows/Fonts/arial.ttf',n); im=Image.new('RGB',(E,H),(250,250,248)); d=ImageDraw.Draw(im)
a=np.concatenate([z[np.isfinite(z)] for z in Z]); lo,hi=np.floor(a.min()-2),np.ceil(a.max()+2); X=lambda v:70+(E-100)*v/s[-1]; Y=lambda v:H-60-(H-130)*(v-lo)/(hi-lo)
st=1 if hi-lo<12 else 2 if hi-lo<26 else 5
for v in np.arange(np.ceil(lo/st)*st,hi+.1,st): d.line((70,Y(v),E-30,Y(v)),fill=(222,222,220)); d.text((22,Y(v)-9),'%d m'%(v+145),font=f(15),fill=(90,90,90))
for v in np.arange(0,s[-1]+1,50 if s[-1]<900 else 200): d.text((X(v)-12,H-52),'%d'%v,font=f(15),fill=(90,90,90))
for z,c,w in ((L,(190,180,160),2),(Z[0],(205,60,50),4),(Z[1],(35,110,190),4)):
    p=[(X(u),Y(v)) for u,v in zip(s,z) if np.isfinite(v)and v>lo]
    if w==2: [d.line(p[i:i+2],fill=c,width=w) for i in range(0,len(p)-1) if abs(p[i][0]-p[i+1][0])<2*ds*(E/s[-1])]
    else: d.line(p,fill=c,width=w)
g=[100*np.nanmax(np.abs(np.diff(z)/ds)) for z in Z]
d.text((70,14),title,font=f(24),fill=(20,20,20)); d.text((70,46),'v101: legnagyobb lejtés %.0f %%'%g[0],font=f(18),fill=(205,60,50)); d.text((400,46),'v102: legnagyobb lejtés %.0f %%'%g[1],font=f(18),fill=(35,110,190)); d.text((730,46),'terepadat (25 m-es rács)',font=f(18),fill=(150,140,120)); d.text((E-150,H-30),'méter az út mentén',font=f(14),fill=(90,90,90))
im.save(out); print(out,'steepest %.1f -> %.1f %%'%tuple(g))
