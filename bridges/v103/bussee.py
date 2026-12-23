import sys,mmap,struct,io; from PIL import Image; n=b'det_sign_busstation_diff.dds'; ims=[]
for k in ('ajka_devecser','papa_region','bakony_region'):
    with open('out_merged/ajka_bakony_v103/%s_scenery.kn5'%k,'rb') as h:
        m=mmap.mmap(h.fileno(),0,access=mmap.ACCESS_READ); a=m.find(n); s=struct.unpack_from('<i',m,a+len(n))[0]; ims.append(Image.open(io.BytesIO(bytes(m[a+len(n)+4:a+len(n)+4+s]))).convert('RGB'))
w,h=ims[0].size; o=Image.new('RGB',(w,h*3+20)); [o.paste(i,(0,j*(h+10))) for j,i in enumerate(ims)]; o.save('bridges/v101/bus_signs.jpg'); print(w,h)
