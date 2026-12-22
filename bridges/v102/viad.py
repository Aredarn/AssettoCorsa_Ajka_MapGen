import sys; sys.path[:0]=['bridges/v102','bridges']; from lidprof import *; import kn5r
W=osm(); q=np.array([30200.,-620.])
for i,(t,P) in W.items():
    if t.get('name','').startswith(('Dózsa György','Szent István völgy','Óváry')) or (t.get('bridge') and np.hypot(*(P-(30050,-460)).T).min()<350): print(i,{k:t[k] for k in('highway','name','bridge','layer','lanes','oneway') if k in t},P[0].round().tolist(),P[-1].round().tolist(),'%.0f m'%np.hypot(*np.diff(P,axis=0).T).sum())
