"""materials of a kn5: shader, properties, textures, for names starting with argv[2]"""
import sys,struct,mmap
f=open(sys.argv[1],'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); u4=lambda p:struct.unpack_from('<I',m,p)[0]
def st(p): n=u4(p); return m[p+4:p+4+n].decode('utf8','replace'),p+4+n
v=u4(6); p=10+(4 if v>5 else 0); n=u4(p); p+=4; T=[]
for _ in range(n): p+=4; a,p=st(p); T.append((a,u4(p))); p+=4+u4(p)
n=u4(p); p+=4
for _ in range(n):
    a,p=st(p); s,p=st(p); fl=(m[p],m[p+1]); p+=2+(4 if v>4 else 0); c=u4(p); p+=4; P=[]
    for _ in range(c): b,p=st(p); P.append((b,round(struct.unpack_from('<f',m,p)[0],3))); p+=40
    c=u4(p); p+=4; X=[]
    for _ in range(c): b,p=st(p); sl=u4(p); w,p=st(p+4); X.append((b,sl,w))
    if a.startswith(tuple(sys.argv[2:])): print(a,s,fl,P,X)
print(len(T),'textures')
