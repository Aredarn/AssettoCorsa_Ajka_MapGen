"""cover.py <kn5 dir> <out prefix> [cell]: top-down map of the drawn ground of a finished map.
-> <prefix>.npz: cov (bit0 near ground, bit1 far ground), zmin (lowest ground height in the cell, local z), x0, y0, cell
   <prefix>.png (dark = sky under the horizon), <prefix>_mesh.txt (triangles per file / material)"""
import sys,glob,numpy as np; sys.path[:0]=['bridges']
import kn5r
from PIL import Image
d=sys.argv[1]; pre=sys.argv[2]; C=float(sys.argv[3]) if len(sys.argv)>3 else 25.0
X0,Y0,X1,Y1=-36000.,-50000.,72000.,62000.
nx,ny=int((X1-X0)/C),int((Y1-Y0)/C)
cov=np.zeros((ny,nx),np.uint8); zmin=np.full((ny,nx),np.inf,np.float32)
stat={}
GROUND=("terrain","lu_","crop_","grass","road","det_asphalt","det_street","det_gravel","det_track","det_paver","det_concrete","water","sand","dirt")
def mark(T,bit):
    A=T[:,:,:2]; mn=A.min(1); mx=A.max(1); big=((mx-mn)>C/2).any(1)
    s=T[~big]
    if len(s):
        zl=s[:,:,2].min(1).astype(np.float32)
        for w in ((1/3,1/3,1/3),(1,0,0),(0,1,0),(0,0,1),(.5,.5,0),(0,.5,.5),(.5,0,.5)):
            c=s[:,0,:2]*w[0]+s[:,1,:2]*w[1]+s[:,2,:2]*w[2]; i=((c[:,0]-X0)//C).astype(int); j=((c[:,1]-Y0)//C).astype(int)
            k=(i>=0)&(i<nx)&(j>=0)&(j<ny); cov[j[k],i[k]]|=bit; np.minimum.at(zmin,(j[k],i[k]),zl[k])
    for t in T[big]:
        a,b,c_=t; i0,j0=int((t[:,0].min()-X0)//C),int((t[:,1].min()-Y0)//C); i1,j1=int((t[:,0].max()-X0)//C),int((t[:,1].max()-Y0)//C)
        I,J=np.meshgrid(np.arange(i0,i1+1),np.arange(j0,j1+1)); I=I.ravel(); J=J.ravel()
        P=np.c_[(I+.5)*C+X0,(J+.5)*C+Y0]
        v0=b[:2]-a[:2]; v1=c_[:2]-a[:2]; v2=P-a[:2]; den=v0[0]*v1[1]-v1[0]*v0[1]
        if abs(den)<1e-9: continue
        u=(v2[:,0]*v1[1]-v1[0]*v2[:,1])/den; v=(v0[0]*v2[:,1]-v2[:,0]*v0[1])/den
        k=(u>=-.05)&(v>=-.05)&(u+v<=1.05)&(I>=0)&(I<nx)&(J>=0)&(J<ny)
        if not k.any(): continue
        z=a[2]+u[k]*(b[2]-a[2])+v[k]*(c_[2]-a[2])-0.5*np.hypot(*(np.cross(b-a,c_-a)[:2]))/max(abs(np.cross(b-a,c_-a)[2]),1e-6)*C*0.7
        cov[J[k],I[k]]|=bit; np.minimum.at(zmin,(J[k],I[k]),z.astype(np.float32))
for f in sorted(glob.glob(d+"/*scenery.kn5")):
    fn=f.replace("\\","/").split("/")[-1]
    for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
        if not rend or len(I)==0 or not mt.lower().startswith(GROUND): continue
        V=kn5r.xyz(A); T=V[np.asarray(I).astype(np.int64)]
        n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); ln=np.linalg.norm(n,axis=1); nz=np.abs(n[:,2])/(ln+1e-9)
        T=T[(nz>0.2)&(ln>0.2)]
        if len(T)==0: continue
        far="FAR" in nm.upper()
        mark(T,2 if far else 1)
        key=(fn,mt,"far" if far else "near"); stat[key]=stat.get(key,0)+len(T)
    print(fn,flush=True)
np.savez_compressed(pre+".npz",cov=cov,zmin=zmin,x0=X0,y0=Y0,cell=C)
im=np.zeros((ny,nx,3),np.uint8); im[cov&1>0]=(60,140,60); im[(cov&1==0)&(cov&2>0)]=(150,190,150)
Image.fromarray(im[::-1][::2,::2]).save(pre+".png")
with open(pre+"_mesh.txt","w") as o:
    for k in sorted(stat): o.write("%s\t%s\t%s\t%d\n"%(k+(stat[k],)))
print("near cells",int((cov&1>0).sum()),"far only",int(((cov&1==0)&(cov&2>0)).sum()))
