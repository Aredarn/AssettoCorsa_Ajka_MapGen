"""lift.py <out.kn5> <in.kn5> : raises everything round the works road's bridge over 73129 (map 3091.5,-4121) so that 73129 is back at the ground's height
and the works road crosses it on a rise. The street had been sunk 5.5 m * smoothstep(1 - r/75) there (streets.underpass_pins); the same amount is added to every
vertex, along the works road (across the street) over LAT times the distance. Same file size: only heights, normals and bounding spheres change."""
import sys,os,mmap,shutil,struct,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D
C=np.array([3091.5,-4121.0]); U=np.array([.928,-.374]); U/=np.hypot(*U); H,R,LAT=5.5,75.0,1.6
def field(x,y):
    s=(x-C[0])*U[0]+(y-C[1])*U[1]; t=(-(x-C[0])*U[1]+(y-C[1])*U[0])/LAT; r=np.hypot(s,t); k=np.clip(1-r/R,0,1); z=H*k*k*(3-2*k); g=np.where(r>1e-6,-H*6*k*(1-k)/R/np.maximum(r,1e-6),0.0)
    ds,dt=g*s,g*t/LAT; return z,ds*U[0]-dt*U[1],ds*U[1]+dt*U[0]
def main(out,src):
    tmp=out; assert not os.path.exists(out); shutil.copyfile(src,tmp); n=nv=0; K={}
    with open(tmp,'r+b') as f:
        m=mmap.mmap(f.fileno(),0); mats,kc,head,L=D.nodes(m)
        for s,e,nm,d in L:
            if not d: continue
            vo,io,h=d
            if np.hypot(h[11]-C[0],-h[13]-C[1])>h[14]+R*LAT+1: continue
            A=np.ndarray((h[5],11),'<f4',m,vo); x,y=A[:,0].astype(float),-A[:,2].astype(float); z,gx,gy=field(x,y); k=z>0
            if not k.any(): continue
            A[k,1]=(A[k,1].astype(float)+z[k]).astype('<f4'); N=A[k,3:6].astype(float); up=N[:,1]; nx,nz=N[:,0]-gx[k]*up,N[:,2]+gy[k]*up; l=np.sqrt(nx*nx+up*up+nz*nz); l[l<1e-9]=1; A[k,3:6]=np.c_[nx/l,up/l,nz/l].astype('<f4')
            n+=1; nv+=int(k.sum()); K[mats[h[7]]]=K.get(mats[h[7]],0)+int(k.sum())
            if nm.startswith('TLN_') or 'FARG' in nm: continue                       # (these share their cell's sphere)
            p=A[:,:3].astype(float); c=(p.min(0)+p.max(0))/2; r=float(np.sqrt(((p-c)**2).sum(1).max()))*1.0001+1e-3
            q=e-17; o=struct.unpack_from('<4f',m,q); assert np.allclose(o[:3],h[11:14],atol=1e-3),(nm,o,h[11:15]); struct.pack_into('<4f',m,q,*map(float,c),r)
            del A
        m.flush(); L2=D.nodes(m)[3]; assert len(L2)==len(L)
    print(os.path.basename(src),n,'meshes',nv,'corners lifted',dict(sorted(K.items(),key=lambda q:-q[1])[:14]))
if __name__=='__main__': main(*sys.argv[1:3])
