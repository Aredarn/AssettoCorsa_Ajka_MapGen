s=open('bridges/v101/offroad.py',encoding='utf8').read()
def rep(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:70]); s=s.replace(a,b)
rep('sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))','sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "v101"))')
rep('"det_kerb", "det_paver", "det_concrete"))\n','"det_kerb", "det_paver", "det_concrete", "det_asphalt", "det_gravel"))      # (v103: a cycle path\'s slab is det_asphalt)\n')
rep('and mt.startswith(("det_concrete", "det_lm_helipad")): shift(','and mt.startswith(tuple(s[7]) if len(s) > 7 else ("det_concrete", "det_lm_helipad")): shift(')
rep('       "move", dx, dy: every piece inside','       "move", dx, dy [, materials]: every piece inside')
open('bridges/v103/offroad2.py','w',encoding='utf8',newline='\n').write(s)
import json
json.dump({'ajka':[[9033.9,-2128.2,4.0,"cut","culvert rail's end in the lane"],[5337.0,-861.9,2.0,"cut","end of the cycle path's slab on the junction"],
 [4833.7,-711.0,2.5,"move","bus shelter's front over the lane",-0.9,0.9,["det_roof","det_wood","det_glass"]],[4833.1,-709.3,0.5,"move","the same shelter's post",-0.9,0.9,["det_metal"]]],
'veszprem':[[32491.1,-3399.3,115.0,"cut","cycle path's slab over the side road's lane"],[31309.7,126.4,1.8,"cut","cycle path's edge on the junction"]]},open('bridges/v103/offroad_spots2.json','w',encoding='utf8'),indent=1)
