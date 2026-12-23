"""pmark.py <region>: painted lines seen in the photos along the numbered roads: share of the photos with a dashed / solid line, per road"""
import os,sys,json,collections,numpy as np; os.environ['TRACK']=sys.argv[1]; sys.path[:0]=['.','vendor']
o=sys.stdout; sys.stdout=sys.stderr; import mly_open as MO; sys.stdout=o
det=json.load(open(MO.DET_CACHE,encoding='utf8')); H=json.load(open(os.path.join(MO.CACHE,'mly_open_guardrail_hits.json'))); ways=MO.load_ways(); ch=MO.chains(ways); ws={w['id']:w for w in ways}
R=collections.defaultdict(list)
for p in H['picks']:
    ci,ref,ps,iid=p[:4]; v=det.get(iid)
    if not v or ci>=len(ch): continue
    S={q[0] for q in v}
    if 'construction--flat--road' not in S: continue
    R[ci].append((float(ps),'marking--continuous--dashed' in S,'marking--continuous--solid' in S))
out=[]
for ci,L in R.items():
    if len(L)<4: continue
    a=np.array(L); out.append((ch[ci][0],a[:,0].max()/1000,len(L),a[:,1].mean(),a[:,2].mean(),((a[:,1]+a[:,2])>0).mean(), ws[ch[ci][1][0]].get('highway') or ws[ch[ci][1][0]].get('cls') or ''))
for r in sorted(out,key=lambda r:r[5]): print('%-7s %-12s %5.1f km %4d photos dashed %3.0f%% solid %3.0f%% any %3.0f%%'%(r[0],r[6],r[1],r[2],100*r[3],100*r[4],100*r[5]))
print(list(ways[0])[:10])
