"""lidprof.py: helper: LiDAR ground (m, map heights: asl - 144.95... see base) at local points, and profiles along OSM ways"""
import sys,json,numpy as np; sys.path[:0]=['.','bridges','vendor']
from pyproj import Transformer
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
OX,OY,B=689700.,5220500.,144.95
tif="cache_ajka/lechner/Veszprem_DTM_25m_opendata_V1.tif"; tf=[float(v) for v in open(tif[:-3]+"tfw").read().split()]
_D=None
ll=Transformer.from_crs(32633,4326,always_xy=True); eov=Transformer.from_crs(4326,23700,always_xy=True)
def lidar(P):
    global _D
    if _D is None: _D=np.asarray(Image.open(tif),np.float32)
    P=np.atleast_2d(P); lo,la=ll.transform(P[:,0]+OX,P[:,1]+OY); E,N=eov.transform(lo,la); c=(np.asarray(E)-tf[4])/tf[0]; r=(np.asarray(N)-tf[5])/tf[3]
    i,j=np.floor(c).astype(int),np.floor(r).astype(int); fc,fr=c-i,r-j; q=np.stack([_D[j,i],_D[j,i+1],_D[j+1,i],_D[j+1,i+1]])
    return (q[0]*(1-fc)+q[1]*fc)*(1-fr)+(q[2]*(1-fc)+q[3]*fc)*fr-B
def osm(f='cache_v102/ring_now.json'):
    T=Transformer.from_crs(4326,32633,always_xy=True); W={}
    for e in json.load(open(f,encoding='utf8'))['elements']:
        if e.get('type')=='way' and (e.get('tags')or{}).get('highway') and e.get('geometry'):
            g=[p for p in e['geometry'] if p]; x,y=T.transform([p['lon'] for p in g],[p['lat'] for p in g]); W[e['id']]=(e['tags'],np.c_[np.array(x)-OX,np.array(y)-OY])
    return W
def along(P,ds=10.):
    s=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; t=np.arange(0,s[-1],ds); return t,np.c_[np.interp(t,s,P[:,0]),np.interp(t,s,P[:,1])]
def chain(W,ids):
    P=W[ids[0]][1]
    for k,i in enumerate(ids[1:]):
        Q=W[i][1]
        if k==0 and min(np.hypot(*(P[0]-Q[0])),np.hypot(*(P[0]-Q[-1])))<min(np.hypot(*(P[-1]-Q[0])),np.hypot(*(P[-1]-Q[-1]))): P=P[::-1]
        if np.hypot(*(P[-1]-Q[-1]))<np.hypot(*(P[-1]-Q[0])): Q=Q[::-1]
        P=np.vstack([P,Q[1:]])
    return P
