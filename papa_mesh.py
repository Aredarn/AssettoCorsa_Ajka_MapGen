import sys,numpy as np; sys.path[:0]=['.','bridges']
import kn5r
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    if mt in("det_street","det_street_old","det_fs_paver") and (np.hypot(bs[0]+2638,-bs[2]-23443)<bs[3]+20 or np.hypot(bs[0]+3840,-bs[2]-24196)<bs[3]+20): 
        V=kn5r.xyz(A); print(nm,mt,fl,"lod",lod,"rend",rend,"bs",[round(float(b)) for b in bs],"verts",len(V))
