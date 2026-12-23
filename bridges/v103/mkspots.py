"""offroad_spots.json = the base list + what v103's own check found (looked at in pictures)"""
import json
B=json.load(open('bridges/v103/offroad_spots_base.json',encoding='utf8'))
ADD={'ajka':[
 [5174.1,218.9,2.0,"post","grave on the road"],[-4733.6,-2311.1,2.0,"post","grave on the road"],
 [-4567.0,-45.2,1.5,"post","chevron sign in the turning lane"],[9033.9,-2128.2,2.0,"cut","culvert rail's end in the lane"],
 [5337.0,-861.9,1.5,"cut","end of the cycle path's slab on the junction"],[4835.2,-711.9,2.5,"move","bus shelter's front over the lane",-0.9,0.9]],
'veszprem':[
 [32491.1,-3399.3,115.0,"cut","cycle path's slab over the side road's lane"],[31309.7,126.4,1.8,"cut","cycle path's edge on the junction"],
 [30988.8,-315.1,3.0,"post","wooden fence over the road's end"],[30988.8,-315.1,6.0,"cut","the rails of the same fence"],
 [29086.5,207.6,2.5,"cut","fence rail end in the lane"],[32313.8,-4354.3,2.5,"cut","fence rail end in the lane"],[32355.3,-4336.9,2.5,"cut","fence rail end in the lane"]]}
for r,q in ADD.items(): B.setdefault(r,[]).extend(q)
json.dump(B,open('bridges/v103/offroad_spots.json','w',encoding='utf8'),indent=1,ensure_ascii=False); print({k:len(v) for k,v in B.items()})
