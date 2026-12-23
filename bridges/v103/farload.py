"""draws and triangles of the far_*.kn5 files (not in cpuload.py) at its places: farload.py dir..."""
import sys,glob,os,numpy as np; sys.path[:0]=['bridges']; import kn5r
P={'Ajka kozpont':(4440,418),'Papa':(-3027,-23864),'Veszprem':(30993,855),'Zirc':(27558,-17711),'8-as Devecser':(-2000,-1500),'Kab-hegy':(12500,5800)}
for D in sys.argv[1:]:
    A=[]
    for f in sorted(glob.glob(D+'/far_*.kn5')):
        for nm,mt,fl,V,I,lod,rend,bs in kn5r.meshes(f):
            if rend and fl[1]: A.append((bs[0],bs[2],bs[3],lod[0],lod[1],len(I)))
    A=np.array(A); print(D,len(A),'far meshes')
    for n,(x,z) in P.items():
        q=np.hypot(A[:,0]-x,A[:,1]-z); k=(q>=A[:,3])&((A[:,4]<=0)|(q<=A[:,4])); print('  %-14s %5d draws %.1f Mtri'%(n,k.sum(),A[k,5].sum()/1e6))
