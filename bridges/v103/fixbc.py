p='bridges/v103/bumpcmp.py'; s=open(p,encoding='utf8').read()
a=s.index("    q=line(ref,x,y); print(")
s=s[:a]+"""    q=line(ref,x,y); R={}
    for v in ('v102','v103'):
        z=np.full(len(q),np.nan)
        for k in KN:
            w=roadz('out_merged/ajka_bakony_%s/%s_scenery.kn5'%(v,k),q); z=np.where(np.isfinite(z),z,w)
        R[v]=z
    l=lidar(q); d=R['v103']-l; i=int(np.nanargmax(np.abs(d))) if np.isfinite(d).any() else 0
    print('%-6s %-20s (%d,%d) %d m | v102 %s | v103 %s | ground %s | v103 furthest from the ground %+.1f m at (%.0f,%.0f)'%(ref,n,x,y,10*len(q),st(R['v102']),st(R['v103']),st(l),d[i],*q[i]),flush=True)
"""
s=s.replace("for ref,n,x,y,k in PL:","KN=('ajka_devecser','ajka_ext','bakony_region','papa_region','veszprem_region')\nfor ref,n,x,y,k in PL:")
open(p,'w',encoding='utf8',newline='\n').write(s)
