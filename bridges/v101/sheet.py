"""sheet.py <out.jpg> <cols> <img...>: a contact sheet with file names"""
import sys
from PIL import Image, ImageDraw
out, cols, fs = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
ims = [Image.open(f) for f in fs]
w, h = 560, 315
S = Image.new("RGB", (w * cols, h * ((len(ims) + cols - 1) // cols)), "white")
for k, (f, im) in enumerate(zip(fs, ims)):
    im = im.resize((w, h)); d = ImageDraw.Draw(im); d.rectangle((0, 0, 300, 16), fill="black"); d.text((4, 2), f.split("/")[-1], fill="white")
    S.paste(im, ((k % cols) * w, (k // cols) * h))
S.save(out, quality=88)
