"""pair.py out.jpg "bal felirat" "jobb felirat" old1 new1 [old2 new2 ...]: before / after pairs with captions"""
import sys
from PIL import Image, ImageDraw, ImageFont
o,l,r=sys.argv[1:4]; fs=sys.argv[4:]; w,h,c=960,540,44
f=ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf",28); n=len(fs)//2
S=Image.new("RGB",(2*w+8,c+n*(h+8)),(20,20,20)); d=ImageDraw.Draw(S)
d.text((12,6),l,font=f,fill=(255,255,255)); d.text((w+20,6),r,font=f,fill=(255,255,255))
for i,p in enumerate(fs): S.paste(Image.open(p).convert("RGB").resize((w,h),Image.LANCZOS),((i%2)*(w+8),c+(i//2)*(h+8)))
S.save(o,quality=90)
