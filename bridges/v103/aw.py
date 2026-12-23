"""the aerial centre-line offsets: how much do they wobble along a way (std of the applied offset within 200 m) against the photo tracks"""
import json,numpy as np,collections
for k in ('ajka','ajka_ext','bakony2','papa','veszprem'):
    try: d=json.load(open('cache_%s/road_widths.json'%k))['ways']
    except FileNotFoundError: print(k,'none'); continue
    n=0; R=[]
    for i,r in d.items():
        p=np.array(r.get('prof') or [],float)
        if len(p)<5: continue
        o=np.array([np.median(p[max(0,j-2):j+3,2]) for j in range(len(p))]); R.append((np.ptp(o),len(p),p[-1,0]-p[0,0],i,np.median(o)))
    R.sort(reverse=True); a=np.array([r[0] for r in R]); print(k,len(d),'ways, offset swing along a way: median %.1f, 75%% %.1f, 90%% %.1f'%tuple(np.quantile(a,[.5,.75,.9])),[(round(r[0],1),int(r[2]),r[3]) for r in R[:5]])
