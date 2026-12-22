import sys,numpy as np; sys.path[:0]=['.','bridges']
import kn5r
bad=0
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    A=np.asarray(A)
    if not np.isfinite(A).all() or (len(A) and np.abs(A[:,:3]).max()>1e6):
        bad+=1; print("BAD",nm,mt,len(A),np.isfinite(A).all())
    I=np.asarray(I)
    if len(I) and (I.max()>=len(A)): print("BADIDX",nm,mt)
print("bad meshes",bad)
