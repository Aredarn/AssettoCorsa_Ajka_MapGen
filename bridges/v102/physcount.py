import sys,re,glob,numpy as np; sys.path[:0]=['bridges']; import kn5r
R=re.compile(r"^\d+[A-Z]"); n=t=0
for f in sys.argv[1:]:
    a=b=0
    for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
        if R.match(nm): a+=1; b+=np.asarray(I).size//3
    print(f.split('/')[-1],a,'pieces',b,'triangles'); n+=a; t+=b
print('all',n,t)
