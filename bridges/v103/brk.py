import sys,pickle,os,numpy as np; sys.path[:0]=['.','vendor']; os.environ['TRACK']='bakony2'
D=pickle.load(open('bridges/dump_bakony2.pkl','rb')); S=D['S']; W=S['ways']; off=np.cumsum([0]+[len(w['P']) for w in W]); m,z=np.array(D['mask'],bool),np.array(D['z'],float)
import bridges_auto as BA
ids=(674117615,674117613,675229116)
def show(m,z,t):
    print('==',t)
    for n,w in enumerate(W):
        if w['id'] in ids:
            s=slice(off[n],off[n+1]); P=np.asarray(w['P']); print(w['id'],w['cls'],'n',n,'prio',w['prio'],'w',round(w['w'],1),'oneway',w.get('oneway'),'term',w.get('term'),'dual',w.get('dual'))
            print('   ',' '.join('(%.0f,%.0f)%.2f%s'%(p[0],p[1],(z[s][k] if m[s][k] else w['z'][k]),'*' if m[s][k] else '') for k,p in enumerate(P)))
show(m,z,'before')
S.setdefault('cont',[]); m2,z2=BA.pins(S,m,z,rail=D['rail'],near_loop=lambda P:(None,D['loop_d']) if len(P)==len(D['loop_d']) else (None,np.full(len(P),1e9)),hw=D['hw'],log=lambda *a:print(*a) if '262672414' in ' '.join(map(str,a)) else None)
show(np.array(m2,bool),np.array(z2,float),'after')
import mainroads as MR, trackcfg
for n,w in enumerate(W): w['z']=np.where(np.array(m2,bool)[off[n]:off[n+1]],np.array(z2,float)[off[n]:off[n+1]],w['z'])
m3,z3=MR.slips(S,(np.array(m2,bool),np.array(z2,float))); print('==== after slips'); show(m3,z3,'slips')
# every road end of the region: how far apart the heights are where links meet other roads, before and after
def ends(m,z):
    zc=np.concatenate([np.where(m[off[n]:off[n+1]],z[off[n]:off[n+1]],w['z']) for n,w in enumerate(W)]); PA=np.vstack([w['P'] for w in W]); R=[]
    for n,w in enumerate(W):
        if not w['cls'].endswith('_link'): continue
        for k in (off[n],off[n+1]-1):
            e=np.hypot(*(PA-PA[k]).T); e[off[n]:off[n+1]]=1e9; j=np.nonzero(e<2.5)[0]
            if len(j): R.append((float(np.abs(zc[j]-zc[k]).max()),'(%.0f, %.0f)'%tuple(PA[k]),w['id']))
    R.sort(reverse=True); print('ends of links: %d, over 0.3 m apart: %d, worst'%(len(R),sum(r[0]>.3 for r in R)),R[:6])
ends(np.array(m2,bool),np.array(z2,float)); ends(m3,z3)
def kink(m,z,t):
    R=[]
    for n,w in enumerate(W):
        if not w['cls'].endswith('_link') or len(w['P'])<3: continue
        q=np.where(m[off[n]:off[n+1]],z[off[n]:off[n+1]],w['z']); g=np.diff(q)/np.maximum(np.hypot(*np.diff(np.asarray(w['P']),axis=0).T),.5); k=int(np.abs(g).argmax()); R.append((round(float(abs(g[k])*100),1),'(%.0f, %.0f)'%tuple(w['P'][k]),w['id']))
    R.sort(reverse=True); print(t,'steepest links %:',R[:7])
kink(np.array(m2,bool),np.array(z2,float),'before'); kink(m3,z3,'after')
