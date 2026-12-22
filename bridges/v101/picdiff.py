"""picdiff.py <before prefix> <after prefix> <sheet.jpg>: the same views before and after, how many pixels differ"""
import sys,glob,os,numpy as np
from PIL import Image
a,b,o=sys.argv[1:4]; T=[]
for f in sorted(glob.glob(a+"*.png")):
    g=b+os.path.basename(f)[len(os.path.basename(a)):]
    if not os.path.exists(g): print("missing",g); continue
    A,B=(np.asarray(Image.open(q).convert("RGB")).astype(int) for q in(f,g)); d=np.abs(A-B).max(2)
    print("%-12s pixels off by more than 8: %.3f %%, by more than 40: %.3f %%, largest %d"%(os.path.basename(f)[len(os.path.basename(a)):-4],100*(d>8).mean(),100*(d>40).mean(),d.max())); T+=[Image.open(f),Image.open(g)]
S=Image.new("RGB",(1120,315*(len(T)//2)))
for i,t in enumerate(T): S.paste(t.convert("RGB").resize((560,315)),((i%2)*560,(i//2)*315))
S.save(o,quality=88)
