s=open('bridges/v101/view_far.py',encoding='utf8').read()
def rep(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:70]); s=s.replace(a,b)
rep('mt=="tree_collision" or lod[0]>0: continue','mt=="tree_collision": continue')
rep("        d=np.hypot(Q[:,0]-bs[0],Q[:,1]+bs[2]).min()-bs[3]\n","        dc=float(np.linalg.norm(np.array(CAM)-np.array([bs[0],-bs[2],bs[1]])))\n        if dc<lod[0] or (lod[1]>0 and dc>lod[1]) or dc-bs[3]>FAR_R or (mt.startswith('tree') and dc-bs[3]>1500): continue\n        cnt[(mt if mt.startswith(('terrain','far_')) else 'other')]=cnt.get((mt if mt.startswith(('terrain','far_')) else 'other'),0)+len(I)\n")
a=s.index('        if d>R and not (("FAR"'); b=s.index('        F=I[k].astype(np.int64)'); s=s[:a]+s[b:]
rep('F=I[k].astype(np.int64)','V=kn5r.xyz(A); F=I.astype(np.int64).reshape(-1,3)')
rep('me.normals_split_custom_set_from_vertices(np.vstack(NN).tolist())','(me.normals_split_custom_set_from_vertices(np.vstack(NN).tolist()) if len(V)<900000 else None)')
rep('import glob\n','import glob\nCAM=list(VW.values())[0][2][1:4]; FAR_R=float(os.environ.get("FAR_R","14000")); cnt={}\n')
rep('c.clip_end=9000','c.clip_end=30000; c.clip_start=.3')
rep('s=bpy.data.lights.new("s","SUN")','print("view tris",cnt,flush=True)\ns=bpy.data.lights.new("s","SUN")')
rep('RP=np.vstack(','roads=roads or [(True,np.zeros((3,3)),np.array([[0,1,2]])),(False,np.zeros((3,3)),np.array([[0,1,2]]))]\nRP=np.vstack(')
open('bridges/v103/view_lod.py','w',encoding='utf8',newline='\n').write(s)
