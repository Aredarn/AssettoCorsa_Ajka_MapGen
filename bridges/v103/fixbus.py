p='detail_textures.py'; s=open(p,encoding='utf8',newline='').read(); a='"det_sign_busstation_diff.png"), "Zirc, autóbusz-állomás", (0, 82, 160),'; assert s.count(a)==1
s=s.replace(a,'"det_sign_busstation_diff.png"), busstation_text(), (0, 82, 160),'); nl='\r\n' if '\r\n' in s else '\n'
b='TEX = os.path.join(HERE, "textures")'; assert s.count(b)==1
s=s.replace(b,nl.join([b,'','','def busstation_text():','    """the town on the bus station: Ajka\'s said "Zirc" in every map up to v102"""','    import trackcfg as TC','    return {"ajka": "Ajka", "ajka_ext": "Ajka", "papa": "Pápa", "veszprem": "Veszprém"}.get(TC.NAME, "Zirc") + ", autóbusz-állomás"','']))
open(p,'w',encoding='utf8',newline='').write(s)
