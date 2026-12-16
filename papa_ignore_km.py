"""profile_ignore_km for papa: the bridges of papa_ignore.py, put on the build's own kilometres by position"""
import struct,glob,io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open("papa_ignore.py",encoding="utf-8").read().split("w=np.ones")[0])
def ai(p):
    f=open(p,'rb').read(); n=struct.unpack_from('<i',f,4)[0]; A=np.frombuffer(f,'<f4',n*5,16).reshape(n,5); return A[:,0].astype(float),-A[:,2].astype(float),A[:,1].astype(float)
AI={}
for d in ("01_noszlop","02_papa","03_bakonyjako"):
    AI[d]=ai("out_papa/ac_track/%s/ai/fast_lane.ai"%d)
X,Y,Z=AI["02_papa"]; seg=np.hypot(np.roll(X,-1)-X,np.roll(Y,-1)-Y); tot=seg.sum(); s0=np.r_[0,np.cumsum(seg)[:-1]]
def at(x,y): i=int(np.hypot(X-x,Y-y).argmin()); return s0[i],float(np.hypot(X-x,Y-y).min())
# the build's log: a village start's km = centre-line sample its AI line begins at
off=[]
for d,km in (("01_noszlop",8.0),("02_papa",30.9),("03_bakonyjako",46.8)):
    q,e=at(AI[d][0][0],AI[d][1][0]); off.append((km*1000-q)%tot); print(d,"start at",round(q),"-> offset",round(off[-1]))
for q in ((-1035,20761),(-1035,20823)):
    print(q,round(at(*q)[0]),at(*q)[1])
bx=[]
for a_,b_,km in win:
    i=int(round(km*100)); x,y=Cx[i]-689700,Cy[i]-5220500; q,e=at(x,y); bx.append((km,q,(b_-a_)/2,e)); print("bridge km %.2f: AI s %.0f (%.1f m off the line)"%(km,q,e))
json.dump(dict(bridges=[[float(v) for v in b] for b in bx],off=off,tot=tot),open("cache_papa/bridge_km.json","w"))
