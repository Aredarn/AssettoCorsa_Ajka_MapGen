"""hoff.py: mainroads.heights tried offline on the LiDAR model for all main roads round Veszprem (no Blender)"""
import os,sys; os.environ['TRACK']='veszprem'; sys.path[:0]=['bridges/v102','.','bridges']
from lidprof import *; import streets as ST, mainroads as MR, dual as DU
W=osm(); ways=[]
for i,(t,P) in W.items():
    c=t['highway']
    if c not in ('primary','secondary','tertiary') or t.get('junction')=='roundabout': continue
    if P[:,0].max()<27300 or P[:,0].min()>34500 or P[:,1].max()<-4200 or P[:,1].min()>2500: continue
    s=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; q=np.linspace(0,s[-1],max(2,int(s[-1]/3)+1)); Q=np.c_[np.interp(q,s,P[:,0]),np.interp(q,s,P[:,1])]
    ways.append(dict(P=Q,w=8.9,prio={'primary':5,'secondary':4,'tertiary':3}[c],id=i,cls=c,ring=False,oneway=t.get('oneway')=='yes',name=t.get('name',''),ref=t.get('ref',''),bridge=t.get('bridge') not in(None,'no'),lanes=ST._lanes(t),z=lidar(Q)))
S=dict(ways=ways,sx=np.concatenate([w['P'][:,0] for w in ways]),sy=np.concatenate([w['P'][:,1] for w in ways]),shw=np.concatenate([np.full(len(w['P']),w['w']/2) for w in ways]),sprio=np.concatenate([np.full(len(w['P']),w['prio']) for w in ways]),swid=np.concatenate([np.full(len(w['P']),n) for n,w in enumerate(ways)]))
DU.apply(ways); n=len(S['sx']); S['sx']=np.concatenate([w['P'][:,0] for w in ways]); S['sy']=np.concatenate([w['P'][:,1] for w in ways]); 
if len(S['sx'])!=n:
    S['swid']=np.concatenate([np.full(len(w['P']),k) for k,w in enumerate(ways)]); S['shw']=np.concatenate([np.full(len(w['P']),w['w']/2) for w in ways]); S['sprio']=np.concatenate([np.full(len(w['P']),w['prio']) for w in ways])
    for w in ways: w['z']=lidar(w['P'])
n=len(S['sx']); m0,z0=DU.pins(S,np.zeros(n,bool),np.zeros(n)); z0=z0-B*0
m,z=MR.heights(S,m0,np.where(m0,z0-B,0),lidar,lambda P:(np.zeros(len(P),int),np.full(len(P),1e3)),4.0)
off=np.cumsum([0]+[len(w['P']) for w in ways])
def show(ids,ds=15):
    print('---',ids)
    for i in ids:
        k=next((k for k,w in enumerate(ways) if w['id']==i),None)
        if k is None: continue
        P=ways[k]['P']; Z=z[off[k]:off[k+1]]; L=lidar(P); q=np.arange(0,len(P),max(1,ds//3))
        print(i,' '.join('(%.0f,%.0f) L%.1f R%.1f'%(*P[j],L[j],Z[j]) for j in q))
if len(sys.argv)>1: show([int(a) for a in sys.argv[1].split(',')])
