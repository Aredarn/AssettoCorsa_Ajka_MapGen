"""the bus station's sign in a finished kn5 (its own file, one link): bustex.py <kn5> <text>. Same size and format, only the picture's bytes change."""
import os,sys,mmap,struct; sys.path[:0]=['.','vendor']; import detail_textures as D, kn5_writer as KW
from PIL import Image
f,text=sys.argv[1:3]; assert os.stat(f).st_nlink==1,'linked file'; assert 'v103' in f and 'steamapps\\common\\assettocorsa' not in os.path.abspath(f).lower()
png=os.path.join('bridges','v103','bus_%s.png'%text[:2].lower().encode('ascii','ignore').decode()); D._text_band(png,text,(0,82,160),(250,250,250),border=(245,245,245))
dds=KW.make_dds(Image.open(png),"DXT1",True); n=b'det_sign_busstation_diff.dds'
with open(f,'r+b') as h:
    m=mmap.mmap(h.fileno(),0); a=m.find(n); size=struct.unpack_from('<i',m,a+len(n))[0]; p=a+len(n)+4; old=bytes(m[p:p+size])
    assert old[:4]==b'DDS ' and size==len(dds) and old[:128]==dds[:128],(size,len(dds),old[:128]==dds[:128])
    if old!=dds: m[p:p+size]=dds; m.flush()
    assert bytes(m[p:p+size])==dds; print(f,'sign now:',text,size,'bytes at',p,'changed',old!=dds)
