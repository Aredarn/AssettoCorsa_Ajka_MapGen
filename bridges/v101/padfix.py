"""padfix.py <kn5>: the hospital's helipad (moved off the lane by offroad.py) follows the slope, 15 cm over the grass, instead of lying half under it. The file is written anew."""
import sys,os,mmap,struct,shutil,numpy as np; sys.path[:0]=['bridges/v101','bridges']; import drawmerge as D
f=sys.argv[1]; tmp=f+".pad.tmp"; fh=open(f,"rb"); m=mmap.mmap(fh.fileno(),0,access=mmap.ACCESS_READ); mats,kc,head,L=D.nodes(m); E=[]
for s,e,nm,d in L:
    if not d or mats[d[2][7]] not in ("det_concrete","det_lm_helipad"): continue
    vo,io,h=d; A=np.ndarray((h[5],11),"<f4",m,vo); x,y,z=A[:,0],-A[:,2],A[:,1]
    k=np.nonzero((abs(x-4813)<11.02)&(abs(y-239)<11.02)&(((abs(z-82.145)<0.02)&((abs(abs(x-4813)-11)<.02)|(abs(abs(x-4813)-10)<.02)))|((abs(z-81.78)<0.02)&(abs(abs(x-4813)-11)<.02))))[0]
    if not len(k): continue
    B=A[k].copy(); B[:,0]-=2.0; g=81.72+0.0575*(B[:,0]-4800.0); top=abs(A[k,1]-82.145)<0.02; B[:,1]=np.where(top,g+0.15+(0.01 if "helipad" in mats[h[7]] else 0),g-0.6)
    P=A[:,:3].astype(float).copy(); P[k]=B[:,:3]; c=np.array(h[11:14] if False else [h[11],h[12],h[13]]); r=max(h[14],float(np.sqrt(((P-c)**2).sum(1).max()))*1.0001); E.append((vo,k,B,e-5,r)); print(nm,mats[h[7]],len(k),"corners, sphere %.1f -> %.1f"%(h[14],r))
m.close(); fh.close(); assert E
shutil.copyfile(f,tmp)
with open(tmp,"r+b") as o:
    for vo,k,B,rp,r in E:
        for q,b in zip(k,B): o.seek(vo+int(q)*44); o.write(b.astype("<f4").tobytes())
        o.seek(rp); o.write(struct.pack("<f",r))
os.replace(tmp,f)
