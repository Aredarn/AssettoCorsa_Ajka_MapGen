"""road 8, box stretch 4200-6650 m: LiDAR, photo median, stored correction, v102, box vc_varoslod; numbers against the photos"""
import sys,numpy as np; sys.path[:0]=['.','bridges/v102','bridges','bridges/v103']; from prof import roadz; import road_heights as RH, wayz
D=np.load('bridges/v103/r8_line.npz'); s,q,l,z=(D[k] for k in ('s','q','l','z')); G=np.load('bridges/v103/r8_line_gps.npz'); g=G['g']; M=G['M']; med=np.interp(s,g,G['med']); n=np.interp(s,g,np.isfinite(M).sum(0)); ph=l+med
zz,ok=RH.dz_line(q); new=roadz('out_boxtest/vc_varoslod/ac_track/ajka_devecser_scenery.kn5',q); m=np.isfinite(new)
print('   s    x,y            seq  LiDAR photo  LiDAR+dz known v102  box')
for i in np.nonzero(m)[0][::5]:
    print('%5.0f (%.0f,%.0f) %3.0f %7.1f %6.1f %7.1f %4.1f %7.1f %6.1f'%(s[i],*q[i],n[i],l[i],ph[i],l[i]+zz[i],ok[i],z[i],new[i]))
for nm,y in (('LiDAR',l),('LiDAR + correction',l+zz),('v102',z),('box',new)):
    e=np.abs(y-ph)[m&np.isfinite(ph)]; print('%-20s |line - photos| median %.2f, 90 %% %.2f, max %.2f'%(nm,*np.quantile(e[np.isfinite(e)],[.5,.9,1])))
