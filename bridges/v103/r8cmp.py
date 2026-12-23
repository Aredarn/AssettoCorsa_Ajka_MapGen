"""road 8, Kislod - Band: LiDAR, v102 and the box / build given, with the photo line"""
import sys,numpy as np; sys.path[:0]=['bridges/v102','bridges','bridges/v103']; from prof import roadz
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
D=np.load('bridges/v103/r8_line.npz'); s,q,l,z=D['s'],D['q'],D['l'],D['z']; G=np.load('bridges/v103/r8_line_gps.npz'); g=G['g']; med=np.interp(g,s,l)+G['med']
n=roadz(sys.argv[1],q); k=np.isfinite(n); a,b=s[k].min(),s[k].max(); m=(s>=a)&(s<=b); mg=(g>=a)&(g<=b)
def upd(y): y=y[m&np.isfinite(y)]; return np.abs(np.diff(y)).sum()-abs(y[-1]-y[0])
gr=lambda y:np.abs(np.gradient(y[k],s[k]))*100
print('%.0f..%.0f m; up and down for nothing: v102 %.1f m, new %.1f m; steepest v102 %.1f %%, new %.1f %%; against the photo line, median / max: v102 %.2f / %.2f, new %.2f / %.2f'%(a,b,upd(z),upd(n),np.nanmax(gr(z)),np.nanmax(gr(n)),*[f(np.abs(np.interp(g[mg],s[k],y[k])-med[mg])) for y in (z,n) for f in (np.nanmedian,np.nanmax)]))
fig,ax=plt.subplots(figsize=(15,5)); ax.plot(s[m],l[m],'g',lw=1,label='LiDAR 25 m'); ax.plot(s[m],z[m],'r',lw=1.3,label='v102'); ax.plot(g[mg],med[mg],'b.',ms=4,label='photos (GPS)'); ax.plot(s[m],n[m],'k',lw=2,label='v103'); ax.grid(alpha=.3); ax.legend(); ax.set_xlabel('m along road 8'); ax.set_ylabel('m'); plt.tight_layout(); plt.savefig(sys.argv[2],dpi=80)
