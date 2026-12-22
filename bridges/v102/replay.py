import pickle,os,sys,numpy as np; os.environ['TRACK']='veszprem'; sys.path[:0]=['.','bridges']
import dual as DU, mainroads as MR
f=open('bridges/v102/mr_dump.pkl','rb')
while True:
    try: q=pickle.load(f)
    except EOFError: break
    if 31024220 not in [i for i,_ in q['ids']]: continue
    g,d,br=q['g'],q['d'],q['br']; hit,top=MR._dips(g,d,br,np.zeros(len(g),bool),0.10)
    y=np.where(q['fx'],q['fz'],np.where(hit|br,top,d)); w=np.where(q['fx'],400.0,np.where(br|hit,1e-4,1.0)); x=DU._smooth(y,w,24.0,ds=3.0)
    for _ in range(3): x=DU._smooth(y,np.where(q['fx'],400.0,w/(1+(np.abs(y-x)/.6)**2)),24.0,ds=3.0)
    G=q['G']
    for p,v in (((30096,-506),105.5),((30186,-622),106.5),((30270,-685),109.5),((30308,-711),110.5)):
        k=int(np.hypot(*(G-p).T).argmin()); print(p,'line %.1f'%(x[k]-145),'street view %.1f'%v)
    print('steepest %.1f %%'%(100*np.abs(np.gradient(x,3.0)).max()))
