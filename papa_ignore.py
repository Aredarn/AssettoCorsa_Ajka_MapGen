"""LiDAR profile with the data left out at the route's bridges: km windows, checked with several lambdas"""
src=open("papa_bridge_dips.py",encoding="utf-8").read(); exec(src.split("i=np.where((s>1500)")[0])
win=[]
for km,id_,nm,ln,i in sorted(seen):
    q=np.interp(s[i],[s[i-8],s[i+8]],[z[i-8],z[i+8]])-z[i]
    if q>0.25: h=ln/2+40; win.append((s[i]-h,s[i]+h,km))
w=np.ones(len(s))
for a_,b_,_ in win: w[(s>=a_)&(s<=b_)]=0.002
for l in (500,200,100,50):
    f=ns["l1_trend_closed"](z,s,L,float(l),pre_sigma_m=20.,weights=w); m=(s>=1500)&(s<=50100); e=(f-z)[m]
    nb=np.ones(len(s),bool)
    for a_,b_,_ in win: nb[(s>=a_)&(s<=b_)]=False
    e2=(f-z)[m&nb]; k=np.diff(f,2)[m[1:-1]]/100.
    print("lambda %d + bridges: away from bridges RMS %.2f, <1 m %.1f%%, p99 %.2f max %.2f | accel 90 km/h RMS %.2f | grade max %.1f%%"%(l,np.sqrt((e2**2).mean()),100*(abs(e2)<1).mean(),np.quantile(abs(e2),.99),abs(e2).max(),625*np.sqrt((k**2).mean()),abs(np.diff(f)[m[:-1]]).max()*10))
    print("   over the bridge DTM:",[(round(c,2),round(float(f[int(round(c*100))]-z[int(round(c*100))]),1)) for _,_,c in win])
print(win)
