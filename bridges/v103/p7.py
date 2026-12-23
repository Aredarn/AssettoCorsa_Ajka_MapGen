f="bridges/v103/mkcor.py"; s=open(f,encoding="utf-8").read()
a="    if (P[:,0]>36100).any()"; assert s.count(a)==1
s=s.replace(a,"    s_=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; g_=np.arange(0,s_[-1],20.); X=np.c_[np.interp(g_,s_,P[:,0]),np.interp(g_,s_,P[:,1])]      # (what lies outside the looked-at box is not known to be missing)\n    if i!=249633810 and ((X[:,0]>26900)&(X[:,0]<36000)&(X[:,1]>-5150)&(X[:,1]<6150)).mean()<.7: out.append((i,nm)); continue\n"+a)
s=s.replace("n=km=0; skip=[]","n=km=0; skip=[]; out=[]").replace("'private left out',skip)","'private left out',skip,'outside the box',out)")
open(f,"w",encoding="utf-8").write(s)
