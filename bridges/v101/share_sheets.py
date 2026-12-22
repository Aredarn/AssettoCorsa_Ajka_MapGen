"""before/after sheets to share: the magenta test sky is swapped for a plain blue one, everything else stays as rendered"""
import sys; sys.path[:0]=[r'G:/SteamLibrary/steamapps/common/Blender/bakony_ac/vendor']
import numpy as np
from PIL import Image,ImageDraw,ImageFont
V="bridges/v101/"; F="C:/Windows/Fonts/"
fb=ImageFont.truetype(F+"segoeuib.ttf",30); ft=ImageFont.truetype(F+"segoeuib.ttf",34)
def load(n,w,h):
    a=np.asarray(Image.open(V+n).convert("RGB")).astype(float); H,W=a.shape[:2]
    key=np.array([205,112,199.])   # the test sky itself: the top rows are not sky in every picture
    lum=a@[.3,.59,.11]; kl=key@np.array([.3,.59,.11])
    k=key/np.linalg.norm(key); c=(a@k)/np.maximum(np.linalg.norm(a,axis=2),1)   # same hue as the test sky
    hue=np.clip((c-.976)/.018,0,1)[...,None]
    t=np.linspace(0,1,H)[:,None,None]
    sky=(np.array([112,164,214.])*(1-t)+np.array([214,228,238.])*t)*np.ones_like(a)
    shade=np.clip((lum/kl-0.55)/0.42,0,1)[...,None]                             # a thin wire is a darker magenta: keep it dark
    out=a*(1-hue)+(sky*shade+np.array([45,48,52.])*(1-shade))*hue
    return Image.fromarray(np.clip(out,0,255).astype("uint8")).resize((w,h),Image.LANCZOS)
def sheet(rows,out,heads,cols=((255,140,120),(140,235,150))):
    w,h,g,T=960,540,10,56; HD=60 if heads else 6
    im=Image.new("RGB",(2*w+3*g,HD+len(rows)*(h+T+g)),(20,26,30)); d=ImageDraw.Draw(im)
    for i,t in enumerate(heads): d.text((g+i*(w+g)+8,10),t,font=ft,fill=cols[i])
    y=HD
    for t,a,b in rows:
        d.text((g+8,y+6),t,font=fb,fill=(235,238,235)); y+=T
        im.paste(load(a,w,h),(g,y)); im.paste(load(b,w,h),(2*g+w,y)); y+=h+g
    im.save(out,quality=90); print(out,im.size)
H=("ELŐTTE – v100","UTÁNA – v101 próba")
sheet([("Burger King melletti híd","v100_br_bk_side.jpg","bk101b_br_bk_side.jpg"),("8-as út, Márkó utáni lehajtó","v100_br_marko_air2.jpg","mk101_br_marko_air2.jpg"),("Városlőd: a vasút a 8-as alatt","v100_va_low.jpg","va101_va_low.jpg")],"megosztas/v101_hidak.jpg",H)
sheet([("Ajka, lámpás gyalogátkelő","b_sig_aj2_drive.jpg","c_sig_aj2_drive.jpg"),("Villanyoszlopok","b_pow_drive.jpg","a_pow_drive.jpg"),("A táj széle","b_hz3_air.jpg","a_hz3_air.jpg")],"megosztas/v101_taj_lampa_oszlop.jpg",H)
sheet([("Veszprém, körgyűrű: a 73-as út hídja a 8-as fölött","r73_rg_73_air.jpg","r73_rg_73_low.jpg"),("Veszprém, keleti csomópont két körforgalommal","r101_rg_e_air.jpg","r101_rg_e_low.jpg")],"megosztas/v101_korgyuru.jpg",("ÚJ – v101 próba (a v100-ban nem volt meg)",),((140,235,150),))
sheet([("Ajka, erőmű: az alállomás belülről","b_sub_drive.jpg","h101_sub_drive.jpg"),("Ajka, erőmű: az alállomás felülről","b_sub_air.jpg","h101_sub_air.jpg"),("Gyár utca, faapríték-telep a vasúti átjárónál","b_yard_air.jpg","h101_yard_air.jpg")],"megosztas/v101_eromu.jpg",H)
sheet([("Veszprém, a 8-as keleti csomópontja","r101_rg_e_air.jpg","v6_rg_e_air.jpg"),("Veszprém, a 73-as út hídja","r73_rg_73_air.jpg","v6_rg_73_air.jpg")],"megosztas/v101_hidvegek.jpg",("ESTE – hibás próba","MOST – javított próba, ez épül"))
sheet([("Burger King: a híd tetején  |  a híd alatt","v6_br_bk_over.jpg","v6_br_bk_under.jpg"),("Keleti csomópont  |  73-as út, vezetőülésből","v6_rg_e_drive.jpg","v6_rg_73_drive.jpg"),("Márkó utáni lehajtó  |  Ajka, lámpás átkelő","v3_br_marko_drive.jpg","v2_sig_aj2_drive.jpg")],"megosztas/v101_indulas.jpg",("v101 – a teljes építés előtti utolsó próbák",),((140,235,150),))
sheet([("Veszprém, a 73-as út hídja a körgyűrűn  |  a 8-as keleti csomópontja","f1_rg_73_air.jpg","f1_rg_e_air.jpg"),("Burger King, a híd tetején  |  Herend, híd a 8-as fölött","f1_br_bk_over.jpg","f1_he_air.jpg"),("Márkó utáni lehajtó  |  Ajka, erőmű","f1_br_marko_air2.jpg","f1_sub_air.jpg")],"megosztas/v101_kesz.jpg",("v101 – a kész, telepített térkép",),((140,235,150),))
