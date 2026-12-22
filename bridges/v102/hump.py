import sys; sys.path[:0]=['bridges/v102','bridges']; import csv,numpy as np
R=[r for r in csv.DictReader(open('bench/v101_run1.csv')) if r['status']=='2']; print(R[0].keys())
for r in R:
    x,y=float(r['x']),-float(r['z'])
    if np.hypot(x-27955,y-617)<95: print(r['clock'],'%.1f %.1f'%(x,y),'h',r['y'],'v',r.get('speed'))
