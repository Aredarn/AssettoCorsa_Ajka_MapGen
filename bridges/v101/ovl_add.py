s=open("bridges/v101/ovl.py").read()
s=s.replace('''houses=[]; posts=[]; roads=[]''','''houses=[]; posts=[]; roads=[]; kerbs=[]; shoulder=0''')
s=s.replace('''    isw=mt.startswith(WALL); isp=mt.startswith(POSTM)''','''    if mt.startswith(("det_kerb","det_paver")):
        T=kn5r.xyz(A)[np.asarray(I).astype(np.int64)]; kerbs.append(np.c_[T[:,:,:2].mean(1),np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)/2]); continue
    if "shoulder" in mt: shoulder+=len(I)
    isw=mt.startswith(WALL); isp=mt.startswith(POSTM)''')
s=s.replace('''with open(out,"w") as o:''','''# rules: kerb / paving outside the towns (no house within 150 m), houses taller than 6 storeys (21 m of wall)
if kerbs and houses:
    Kb=np.concatenate(kerbs); hc=np.array([((h[0]+h[2])/2,(h[1]+h[3])/2) for h in houses])
    hk=set(map(tuple,np.floor(hc/150).astype(int)))
    kk=np.floor(Kb[:,:2]/150).astype(int); far=np.array([not any((a+dx,b+dy) in hk for dx in (-1,0,1) for dy in (-1,0,1)) for a,b in kk])
    cl=collections.Counter(map(tuple,np.floor(Kb[far,:2]/500).astype(int)))
    for (a,b),n in cl.most_common(): res["kerb_or_paving_outside_town"].append((a*500+250.0,b*500+250.0,"%d triangles"%n))
for h in houses:
    if h[5]-h[4]>21.5 and not h[6].startswith("det_clad"): res["house_over_6_storeys"].append(((h[0]+h[2])/2,(h[1]+h[3])/2,h[6],"%.0f m"%(h[5]-h[4])))
if shoulder: res["shoulder_material_triangles"].append((float(shoulder),0.0,"shoulder"))
with open(out,"w") as o:''')
open("bridges/v101/ovl.py","w").write(s); print("ok")
