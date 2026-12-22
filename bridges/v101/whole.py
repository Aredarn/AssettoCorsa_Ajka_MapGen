"""whole.py <dir>: does every kn5 / png / ini / ai / json of a track folder read to its end (after the restart 2026-12-22)"""
import sys,os,glob,mmap,json,struct; sys.path[:0]=["bridges/v101"]; import drawmerge as D
W=sys.argv[1]; bad=0
for f in sorted(glob.glob(W+"/**/*",recursive=True)):
    if os.path.isdir(f): continue
    n=os.path.getsize(f); e=f.rsplit(".",1)[-1].lower()
    try:
        if n==0: raise ValueError("empty")
        with open(f,"rb") as h: b=h.read(4096); h.seek(max(0,n-4096)); t=h.read()
        if n>8192 and (not any(t) or not any(b)): raise ValueError("zeros")
        if e=="kn5":
            with open(f,"rb") as h:
                m=mmap.mmap(h.fileno(),0,access=mmap.ACCESS_READ)
                if n>1e6: mats,kc,he,L=D.nodes(m); print("%-34s %11d bytes, %d nodes, read to the end"%(os.path.basename(f),n,len(L)))
        elif e=="json": json.load(open(f,encoding="utf-8-sig"))
        elif e=="png":
            from PIL import Image; Image.open(f).load()
        elif e=="ini" and b"\0" in open(f,"rb").read(): raise ValueError("zero bytes")
        elif e=="ai":
            v,c=struct.unpack_from("<ii",b); 
            if v!=7 or c<=0: raise ValueError("ai header %s"%((v,c),))
    except Exception as x: bad+=1; print("BAD",f,n,repr(x)[:120])
print("files bad:",bad)
