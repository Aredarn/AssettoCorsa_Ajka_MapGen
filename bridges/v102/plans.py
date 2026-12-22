"""plans.py <new kn5> <out dir> name:x,y,r ...: plan views before (v101) | after, side by side"""
import sys,os,numpy as np; sys.path[:0]=['bridges','vendor']; import kn5r
from PIL import Image,ImageDraw
OLD='out_merged/ajka_bakony_v101/veszprem_region_scenery.kn5'
B={a.split(':')[0]:tuple(float(v) for v in a.split(':')[1].split(',')) for a in sys.argv[3:]}
SG=('det_sg','det_sign_','det_priority','det_warn','det_chevron','det_limit')
col=lambda m: (60,60,66) if m.startswith('road_asph') else (74,78,84) if m.startswith(('det_street','det_asphalt')) else (245,245,245) if m.startswith('det_paint') else (190,170,140) if m.startswith(('det_kerb','det_paver','det_concrete')) else (110,95,80) if m.startswith(('road_','det_edge')) else (240,60,60) if m.startswith('det_metal') else (60,140,255) if m.startswith(SG) else (230,150,40) if m.startswith('det_wood') else (150,110,80) if m.startswith(('det_roof','det_clad')) else None
Z=lambda m: 0 if m.startswith(('road_sh','det_edge')) else 1 if m.startswith(('road_','det_street','det_asph')) else 2 if m.startswith(('det_kerb','det_pav','det_conc')) else 3 if m.startswith('det_paint') else 4 if m.startswith(('det_roof','det_clad')) else 6 if m.startswith(SG) else 5
def draw(F):
    D={k:[] for k in B}
    for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(F):
        c=col(mt)
        if not rend or not len(I) or c is None: continue
        T=None
        for k,(x,y,r) in B.items():
            if np.hypot(bs[0]-x,-bs[2]-y)>bs[3]+r*1.42: continue
            if T is None: T=kn5r.xyz(A)[np.asarray(I,np.int64)]
            q=(np.abs(T[:,:,0].mean(1)-x)<r+20)&(np.abs(T[:,:,1].mean(1)-y)<r+20)
            if q.any(): D[k].append((Z(mt),c,T[q]))
    out={}
    for k,(x,y,r) in B.items():
        n=900; s=n/(2*r); im=Image.new('RGB',(n,n),(38,60,36)); d=ImageDraw.Draw(im)
        for z,c,T in sorted(D[k],key=lambda t:t[0]):
            for t in T[np.argsort(T[:,:,2].max(1))]:
                p=[((v[0]-x+r)*s,(y+r-v[1])*s) for v in t]; d.polygon(p,fill=c,outline=c if z==3 else None)
                if z==6: q=np.mean(p,0); d.ellipse((q[0]-3,q[1]-3,q[0]+3,q[1]+3),fill=c)
        out[k]=im
    return out
a,b=draw(OLD),draw(sys.argv[1]); os.makedirs(sys.argv[2],exist_ok=True)
for k in B:
    im=Image.new('RGB',(1810,930),(20,20,20)); d=ImageDraw.Draw(im); im.paste(a[k],(0,30)); im.paste(b[k],(910,30)); d.text((8,8),'%s (%.0f, %.0f) +-%.0f m   v101'%(k,*B[k]),fill=(255,255,0)); d.text((918,8),'v102',fill=(255,255,0)); im.save('%s/%s.png'%(sys.argv[2],k))
print(list(B))
