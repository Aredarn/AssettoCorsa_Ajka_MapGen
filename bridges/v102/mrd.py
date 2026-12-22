import pickle,sys,numpy as np
f=open('bridges/v102/mr_dump.pkl','rb')
while True:
    try: q=pickle.load(f)
    except EOFError: break
    ids=[i for i,_ in q['ids']]
    if not set(ids)&{31024220,31024224,30961961}: continue
    print(q['ids'])
    G=q['G']
    for k in range(0,len(G),4):
        if G[k,0]<30400: print('%4.0f (%.0f,%.0f) d%.1f %s%s%s top%.1f x%.1f %s'%(q['g'][k],*G[k],q['d'][k]-145*0,'B' if q['br'][k] else '-','H' if q['hit'][k] else '-','K' if q['keepout'][k] else '-',q['top'][k],q['x'][k],'fix %.1f'%q['fz'][k] if q['fx'][k] else ''))
