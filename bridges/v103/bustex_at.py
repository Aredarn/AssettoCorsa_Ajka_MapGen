"""which bus station sign each finished kn5 carries: reads the texture table properly. bustex_at.py kn5..."""
import sys,struct,mmap,io,hashlib
from PIL import Image
for f in sys.argv[1:]:
    h=open(f,'rb'); m=mmap.mmap(h.fileno(),0,access=mmap.ACCESS_READ); v,=struct.unpack_from('<I',m,6); p=10+(4 if v>5 else 0); n,=struct.unpack_from('<I',m,p); p+=4; got=None
    for _ in range(n):
        p+=4; l,=struct.unpack_from('<I',m,p); nm=bytes(m[p+4:p+4+l]).decode(); p+=4+l; s,=struct.unpack_from('<I',m,p); p+=4
        if nm=='det_sign_busstation_diff.dds': got=(s,hashlib.md5(m[p:p+s]).hexdigest()[:8]); d=bytes(m[p:p+s])
        p+=s
    print(f.split('/')[-2:],got,n)
    if got and got[0]>1000: Image.open(io.BytesIO(d)).convert('RGB').save('bridges/v103/busat_%s_%s.png'%tuple(f.split('/')[-2:]))
