"""the divided roads' own height lines (dual.json, dual_ring.json, dual_clear.json applied) against the photo heights"""
import sys,os,numpy as np; os.environ.setdefault('TRACK','veszprem'); sys.path[:0]=['.','bridges/v102','bridges','bridges/v103']; import road_heights as RH, dual as DU
W,P,A,Q=RH._tables(lambda *a:0)
for n,c in enumerate(DU.corridors()):
    g=np.arange(0,c['L'][-1],10.); G=np.c_[np.interp(g,c['L'],c['P'][:,0]),np.interp(g,c['L'],c['P'][:,1])]; z=np.interp(g,c['L'],c['z'])
    from lidprof import lidar
    base=144.95 if z.mean()<250 and abs(np.median(lidar(G)-z))<20 else 0; RH_s=RH._smoother; 
    dz,ok,cnt,sp=RH.solve(G,z,P,A-base,Q,near=16.)
    print('corridor',n,'%.1f km'%(g[-1]/1000),'z base',base,'known %.0f%%'%(100*ok.mean()),'max %.1f'%np.abs(dz).max())
    k=0
    while k<len(dz):
        if abs(dz[k])>.5:
            j=k
            while j+1<len(dz) and abs(dz[j+1])>.5: j+=1
            q=k+int(abs(dz[k:j+1]).argmax()); print('   s %5.0f..%5.0f  %+.1f m at (%.0f,%.0f) %d seq spread %.1f'%(g[k],g[j],dz[q],*G[q],cnt[q],sp[q])); k=j
        k+=1
