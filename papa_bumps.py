"""how bumpy: the radar model with lambda 100 (the driver's "too much bumps", 2026-11-17) against LiDAR with several lambdas"""
import glob, math, re, os
exec(open("papa_bridge_dips.py", encoding="utf-8").read().split("a=ns[")[0])
from PIL import Image
ll=Transformer.from_crs(32633,4326,always_xy=True); lo,la=ll.transform(Cx,Cy); n=2**13
tx=(np.array(lo)+180)/360*n*256; ty=(1-np.arcsinh(np.tan(np.radians(la)))/math.pi)/2*n*256
F={}
for f in glob.glob("cache_papa/dem/*"):
    m_=re.findall(r"\d+",os.path.basename(f)); F[tuple(int(v) for v in m_[-2:])]=f
I={}
def px(i,j):
    k=(i//256,j//256)
    if k not in I:
        f=F.get(k) or F.get(k[::-1]); a_=np.asarray(Image.open(f).convert("RGB"),float); I[k]=a_[...,0]*256+a_[...,1]+a_[...,2]/256-32768
    return I[k][j%256,i%256]
R=np.empty(len(s))
for q,(u,v) in enumerate(zip(tx-.5,ty-.5)):
    i,j=int(u),int(v); a_,b_=u-i,v-j; R[q]=(px(i,j)*(1-a_)+px(i+1,j)*a_)*(1-b_)+(px(i,j+1)*(1-a_)+px(i+1,j+1)*a_)*b_
m=(s>=1500)&(s<=50100); g=ns["gauss_closed"]
def bump(nm,f):
    k=np.diff(f,2)[m[1:-1]]/100.; band=(g(f,3.)-g(f,12.))[m]; v=25.0   # 90 km/h
    e=(f-z)[m]; sg=np.sign(np.diff(f))[m[:-1]]
    print("%-24s swell 30-120 m band RMS %.3f m | vertical accel at 90 km/h RMS %.2f p99 %.2f m/s2 | crests+dips per km %.1f | vs LiDAR RMS %.2f, <1 m %.0f%%"%(nm,np.sqrt((band**2).mean()),v*v*np.sqrt((k**2).mean()),v*v*np.quantile(abs(k),.99),(np.diff(sg)!=0).sum()/(m.sum()/100.),np.sqrt((e**2).mean()),100*(abs(e)<1).mean()))
f=lambda q,l:ns["l1_trend_closed"](q,s,L,float(l),pre_sigma_m=20.)
bump("radar lambda 100",f(R,100)); bump("radar lambda 500",f(R,500))
for l in (500,200,100,50,25): bump("LiDAR lambda %d"%l,f(z,l))
