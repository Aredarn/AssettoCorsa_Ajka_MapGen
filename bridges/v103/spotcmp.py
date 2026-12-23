"""spots of the road check that are in a lane (not plants / ground / car park), against the base list of things to take off (OLD) and against what was left on purpose in the installed map (left): spotcmp.py region <installed check txt>"""
import re,sys,json; r,old=sys.argv[1:3]; B=json.load(open('bridges/v103/offroad_spots_base.json')).get(r,[])
def rd(f,lane=True):
    out=[]
    for l in open(f,encoding='utf8'):
        if lane and 'IN THE LANE' not in l: continue
        m=re.match(r'\s+(\S.*?)\s+\((-?[\d.]+), (-?[\d.]+)\)\s+([\d.]+) x\s+([\d.]+) m\s+([\d.]+) m2\s+(-?[\d.]+)\.\.(-?[\d.]+)',l)
        if m and m[1] not in('ground','plants') and 'explained' not in m[1]: out.append((float(m[2]),float(m[3]),float(m[6]),l.strip()[:150]))
    return out
N,O=rd('bridges/v103/check_onroad_%s.txt'%r),rd(old,False); c=dict(OLD=0,left=0,NEW=0)
for x,y,a,l in N:
    t='OLD' if any(abs(b[0]-x)<8 and abs(b[1]-y)<8 for b in B) else 'left' if any(abs(o[0]-x)<6 and abs(o[1]-y)<6 and o[2]>0.5*a for o in O) else 'NEW'; c[t]+=1
    if t=='NEW': print(l)
print(r,len(N),'spots:',c,'| the installed one had',len(rd(old)),'in a lane; base list',len(B))
