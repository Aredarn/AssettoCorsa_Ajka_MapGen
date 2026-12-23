"""draw calls and triangles in range at busy places, lodIn counted too: <dir> ..."""
import sys,glob,mmap,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D
PL={'Ajka':(4440,418),'8 Ajka N':(4935,-3745),'8 Varoslod':(11500,-4990),'Farkasgyepu':(8389,-11004),'Papa':(-3027,-23864),'Veszprem':(30993,855),'Zirc':(27558,-17711)}
for X in sys.argv[1:]:
    A=[]
    for fn in glob.glob(X+'/*scenery.kn5')+glob.glob(X+'/far_*.kn5'):
        f=open(fn,'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); A+=[(d[2][11],d[2][13],d[2][14],d[2][9],d[2][10],d[2][6],d[2][2]) for s,e,n,d in D.nodes(m)[3] if d and d[2][15] and d[2][3]]
    A=np.array(A,float); print(X.split('/')[-1],len(A),'drawn meshes')
    for n,(x,z) in PL.items(): q=np.hypot(A[:,0]-x,A[:,1]-z)-A[:,2]; s=((A[:,4]<=0)|(q<A[:,4]))&(q+A[:,2]*0>=A[:,3]-2*A[:,2]*0-0) ; s&=(A[:,3]<=0)|(np.hypot(A[:,0]-x,A[:,1]-z)>=A[:,3]); print('   %-12s %5d draws %5.1f M triangles, shadow casters < 400 m %4d (%.2f M)'%(n,s.sum(),A[s,5].sum()/1e6,(s&(q<400)&(A[:,6]>0)).sum(),A[s&(q<400)&(A[:,6]>0),5].sum()/1e6))
