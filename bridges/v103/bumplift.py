import sys,numpy as np; sys.argv=[sys.argv[0]]+sys.argv[1:]; sys.path[:0]=['bridges/v103']
import builtins; src=open('bridges/v103/bumpcmp.py',encoding='utf8').read().split('for ref,n,x,y,k in PL:')[0]; exec(src)
ref,x,y,k=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]),sys.argv[4]; q=line(ref,x,y); a,b=[roadz(v+'/%s_scenery.kn5'%k,q) for v in ('out_merged/ajka_bakony_v103','out_merged/_lift_t')]; l=lidar(q)
for i in range(0,len(q),2): print('%4d (%.0f,%.0f) v102 %.2f v103 %.2f ground %.2f'%(i*10,*q[i],a[i],b[i],l[i]))
