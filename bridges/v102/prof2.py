import sys; sys.path[:0]=['bridges/v102','bridges']; from prof import *
K='out_merged/ajka_bakony_v101/veszprem_region_scenery.kn5'
import csv
R=[r for r in csv.DictReader(open('bench/v101_run1.csv')) if r['status']=='2']; P=np.array([(float(r['x']),-float(r['z'])) for r in R]); H=np.array([float(r['y']) for r in R])
d=np.hypot(*(P-(27970,612)).T)<140; P,H=P[d],H[d]; k=np.r_[True,np.hypot(*np.diff(P,axis=0).T)>2]; P,H=P[k],H[k]
Z=roadz(K,P); L=lidar(P)
for p,h,z,l in zip(P,H,Z,L): print("(%.0f,%.0f) car %.2f road %.2f lidar %.2f  car-road %+.2f"%(*p,h,z,l,h-z))
