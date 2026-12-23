import sys,mmap; sys.path[:0]=['bridges/v101']; import drawmerge as D
for fn in sys.argv[1:]:
    f=open(fn,'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
    try: print(fn,len(m),len(D.nodes(m)[3]),'nodes ok')
    except Exception as e: print(fn,len(m),type(e).__name__,str(e)[:120])
