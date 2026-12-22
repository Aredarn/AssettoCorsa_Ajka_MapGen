"""names.py <kn5>: mesh names without digits, counted (with x,y range)"""
import sys,re,collections; sys.path[:0]=['.','bridges']; import kn5r
C=collections.Counter()
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[1]): C[(re.sub(r'\d+','#',nm)[:40],mt if 'patch' in nm.lower() or 'rim' in nm.lower() else '')]+=1
for k,v in C.most_common(400):
    if re.search(sys.argv[2],k[0],re.I): print(v,k)
