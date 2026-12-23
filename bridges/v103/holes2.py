"""holefill.py for the two rebuilt regions side by side (12 cores, ~2.1 GB each): holes2.py <kn5 dir> <out dir>. Each part only looks where its own file has roads and only its own file is taken."""
import os,shutil,subprocess,sys
W,O=sys.argv[1:3]; os.makedirs(O,exist_ok=True); L=[]
for k in ('veszprem_region','bakony_region'):
    o=O+'_'+k; shutil.rmtree(o,ignore_errors=True); os.makedirs(o); lg=open('bridges/v103/holes_%s.txt'%k,'w')
    L.append((k,o,lg,subprocess.Popen([sys.executable,'-X','utf8','holefill.py',W,o],env=dict(os.environ,HOLE_ONLY=k),stdout=lg,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)))
bad=0
for k,o,lg,p in L:
    r=p.wait(); lg.close(); t=open('bridges/v103/holes_%s.txt'%k,encoding='utf8',errors='replace').read(); print(k,'rc',r,[l for l in t.splitlines() if l.startswith('filled')]); bad|=r
    f=o+'/%s_scenery.kn5'%k
    if r==0 and os.path.exists(f): os.replace(f,O+'/%s_scenery.kn5'%k)
    shutil.rmtree(o,ignore_errors=True)
sys.exit(bad)
