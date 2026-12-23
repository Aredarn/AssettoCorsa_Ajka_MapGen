"""the three offline tools write beside their file and move it into place in one step (a box may be reading it)"""
import re
for f,a,b in (("road_heights.py",'Mapillary contributors, CC BY-SA 4.0; road_heights.py"), open(FILE, "w"))','Mapillary contributors, CC BY-SA 4.0; road_heights.py"), o_)'),
              ("rails.py",'Street View looked at for the ajka list"), open(FILE, "w"))','Street View looked at for the ajka list"), o_)'),
              ("paint_plan.py",'src="Mapillary contributors, CC BY-SA 4.0"), open(FILE, "w"))','src="Mapillary contributors, CC BY-SA 4.0"), o_)')):
    s=open(f,encoding="utf-8",newline="").read(); assert s.count(a)==1,(f,s.count(a)); i=s.rindex("    json.dump(",0,s.index(a)); nl="\r\n" if "\r\n" in s else "\n"
    e=s.index(a)+len(a); body=s[i:e].replace(a,b)
    s=s[:i]+'    with open(FILE + ".tmp", "w") as o_:'+nl+"    "+body+nl+'    os.replace(FILE + ".tmp", FILE)'+s[e:]
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
