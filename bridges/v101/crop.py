"""crop.py out.jpg scale img x0,y0,x1,y1 ...: parts of pictures side by side, enlarged"""
import sys
from PIL import Image
s=float(sys.argv[2]); T=[]
for i in range(3,len(sys.argv),2):
    im=Image.open(sys.argv[i]).convert("RGB").crop(tuple(map(int,sys.argv[i+1].split(",")))); T.append(im.resize((int(im.width*s),int(im.height*s)),Image.LANCZOS))
W=sum(t.width for t in T)+6*len(T); o=Image.new("RGB",(W,max(t.height for t in T))); x=0
for t in T: o.paste(t,(x,0)); x+=t.width+6
o.save(sys.argv[1],quality=92)
