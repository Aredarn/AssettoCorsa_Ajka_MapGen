p='bridges/v103/LISTA.md'; s=open(p,encoding='utf8').read().rstrip('\n'); m='- 09:40 ÁTNÉZÉS'
assert m not in s
s+='''
- 09:40 ÁTNÉZÉS az összerakott öt terület útjain (onroad_t.py, spotcmp.py; steep_asph.py = felálló aszfalt; képek k_, m*, n*, p*, q*, r*, s* sheet.jpg):
  - HIBA, javítva a kódban (mainroads.py, blend): a körút mellett a fotókból mért magasság kétszer számított; 82-es, híd vége (32884,-151): 2 m-es aszfaltkupac, és (32715,-153): 0.65 m púp. Próbadoboz vb82: eltűnt.
  - HIBA, javítva (mainroads.slips): körforgalom vagy főút mellett futó felhajtó ferdén állt: 73-as körforgalom (31716,-2638) 1.3 m, 8313 a 8-asnál (22853,1689) 1.2 m. Próbadobozok vb82b, vb82c, vb8313.
  - Buszállomás felirata: Ajkán és Pápán is "Zirc, autóbusz-állomás" volt (v102-ig mindig). Kód: detail_textures.busstation_text; a kész ajka és papa kn5-ben a kép kicserélve (bustex.py).
  - Sávban maradt tárgyak a levétel előtt (v102/v101 kész térkép): ajka 47 (41), ajka_ext 0 (2), bakony2 2 (9), papa 7 (19), veszprem 30 (20, de fél város). Az újak közül ami útban van: mkspots.py.
  - Maradék: a cseszneki várkapu széle egy magánúton (28055,27755), házsarkok keskeny utcákban (28519,-5219), (28426,-4998); a (32491,-3399) mellékúton a kerékpárút 207 m-en a sávra lóg (a kilógó rész lekerül).
  - bakony2 és veszprem újra épül (revesz.sh), a másik három kész marad.
'''
open(p,'w',encoding='utf8',newline='\n').write(s)
