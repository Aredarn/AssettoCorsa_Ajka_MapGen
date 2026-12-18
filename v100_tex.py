"""are the textures of the region kn5s really the same files? (md5)"""
import sys,os,mmap,hashlib; H=os.path.dirname(os.path.abspath(__file__)); os.chdir(H); sys.path[:0]=[H,H+'/bridges']
from kn5r import U,st
S={}; N={}
R=dict(ajka="ajka_devecser",ext="ajka_ext",bak="bakony_region",papa="papa_region")
for k,f in R.items():
    fh=open("out_merged/ajka_bakony/"+f+"_scenery.kn5","rb"); m=mmap.mmap(fh.fileno(),0,access=mmap.ACCESS_READ); v=U(m,6); q=10+(4 if v>5 else 0); n=U(m,q); q+=4; S[k]={}
    for _ in range(n): q+=4; a,q=st(m,q); s=U(m,q); h=hashlib.md5(m[q+4:q+4+s]).hexdigest(); S[k][h]=s; N.setdefault(a,set()).add(h); q+=4+s
print("same name, different content:",sum(len(v)>1 for v in N.values()),[a for a,v in N.items() if len(v)>1][:8])
def g(*k): d={}; [d.update(S[i]) for i in k]; return round(sum(d.values())/1e6)
print("all",sum(g(k) for k in S),"unique",g(*S),"ext+papa",g("ext","papa"),"ajka",g("ajka"),"bak",g("bak"))
