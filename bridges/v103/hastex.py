import sys,mmap,glob
for f in sorted(glob.glob(sys.argv[1]+'/*scenery.kn5')):
    with open(f,'rb') as h:
        m=mmap.mmap(h.fileno(),0,access=mmap.ACCESS_READ); a=m.find(sys.argv[2].encode()); n=0; p=0
        while (p:=m.find(sys.argv[2].encode(),p))>=0: n+=1; p+=5
        print(f.split('/')[-1],'first at',a,'times',n,m[max(a-12,0):a+60] if a>=0 else '')
