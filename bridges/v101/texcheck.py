"""texcheck.py <track dir>: every texture a material names must be in its own kn5 or in one listed before it, in every models_*.ini (headers only)"""
import sys,struct,glob,os,re
D=sys.argv[1]; C={}
def head(f):
    h=open(f,'rb'); I=lambda: struct.unpack('<i',h.read(4))[0]; S=lambda: h.read(I()).decode('utf8','replace')
    assert h.read(6)==b'sc6969'; v=I()
    if v>5: I()
    T=set(); U={}
    for _ in range(I()): I(); n=S(); T.add(n.lower()); h.seek(I(),1)
    for _ in range(I()):
        m=S(); S(); h.read(2)
        if v>4: I()
        for _ in range(I()): S(); h.read(40)
        for _ in range(I()): S(); I(); U.setdefault(S().lower(),m)
    return T,U
bad={}; inis=sorted(glob.glob(D+'/models_*.ini'))
for i in inis:
    fs=re.findall(r'FILE=(\S+)',open(i,encoding='utf8').read()); have=set()
    for f in fs:
        p=os.path.join(D,f)
        if not os.path.exists(p): bad[(f,'FILE MISSING')]=i; continue
        if f not in C: C[f]=head(p)
        T,U=C[f]; have|=T
        for t,m in U.items():
            if t not in have: bad.setdefault((f,t),(os.path.basename(i),m))
print(len(inis),'layouts,',len(C),'kn5s,',sum(len(u) for _,u in C.values()),'texture uses, not found:',len(bad))
for k,v in list(bad.items())[:20]: print(' ',k,v)
