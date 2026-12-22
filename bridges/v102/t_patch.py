import os,sys,time; os.environ['TRACK']='veszprem'; sys.path[:0]=['.']; import numpy as np,ast
src=open('roadnet.py',encoding='utf-8').read(); i=src.index('def _patch_area'); j=src.index('def _footpath_band'); ns={'np':np}; exec(src[i:j],ns)
n=20000; V=np.array([(k*1.0,s) for k in range(n) for s in (0,1.0)]+[(0,100),(2,100),(0,103)]); q=np.random.default_rng(1).permutation(len(V)); inv=np.argsort(q)
F=[(2*k,2*k+2,2*k+3) for k in range(n-1)]+[(2*k,2*k+3,2*k+1) for k in range(n-1)]+[(2*n,2*n+1,2*n+2)]; F=inv[np.array(F)]; V=V[q]
t=time.time(); A=ns['_patch_area'](F,V); print('strip',A[:-1].min(),A[:-1].max(),'scrap',A[-1],'%.2f s'%(time.time()-t))
