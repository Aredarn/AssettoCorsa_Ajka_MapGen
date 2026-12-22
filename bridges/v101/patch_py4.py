s=open("plant_yard.py",encoding="utf-8").read()
old='''            n["substation_fence_panels"] = fence(B, Q, gap_near=Q[k] + (Q[(k + 1) % len(Q)] - Q[k]) * 0.08)
'''
new='''            n["substation_fence_panels"] = fence(B, Q, gap_near=Q[k] + (Q[(k + 1) % len(Q)] - Q[k]) * 0.08)
            n["substation_gravel_tris"] = drape(B, Q, "det_yard", dz=0.05)     # (a switchyard stands on gravel)
'''
assert s.count(old)==1; s=s.replace(old,new)
open("plant_yard.py","w",encoding="utf-8").write(s); print("ok")
