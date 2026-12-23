p='bridges/v103/LISTA.md'; s=open(p,encoding='utf8').read()
a=s.index('| # | user'); b=s.index('## G. Teljes')
s=s[:a]+"""| # | user's point | proof (finished files, 2026-12-23) | state |
|---|---|---|---|
| 1 | no random S bends in straights | built road, all five regions (check_built.txt, bcount.py): v102 453 of 2909 straight 200 m pieces swing (15.6 %), v103 17 of 4014 (0.4 %, worst +-0.8 m at (613,-9921)); two places over the aerial photo (aerchk.py): v103 lies on the road, v102 beside it | done |
| 2 | road 8 even, Varoslod uphill first | road 8, 9.6 km Kislod - Varoslod against ~15 photo drives (r8final3.py): median 0.16 m, 90 % 0.86 m (v102 0.71 / 3.25); seven Street View points -0.7..+1.5 m (v102 down to -8.0); steepest Varoslod 5.7 % (7.9), Kislod 5.3 % (10.9), 83 Farkasgyepu 6.8 % (11.6), 7309 Halimba 7.2 % (8.3), 73129 5.7 % (13.6, see G 15:46); bumpcmp.txt; 8as_magassag_kesz.png | done |
| 3 | guard rails where needed | from photos / by rule, m: ajka 11103 / 758 + median 2839, ajka_ext 4354 / 211, bakony2 1774 / 5148 + 7132, papa 4176 / 1678, veszprem 2627 / 1197 + 10567; v102 had none from photos | done |
| 4 | ALL of Veszprem, eastern link with its roundabouts | miss103.py: every street of the town has asphalt, only roads beyond the edge of the map are open (veszprem_utak_kesz.png); link, three roundabouts, bridge: v103_veszprem.jpg | done |
| 5 | back roads older, no paint where none in reality | km without lines / centre line only / all lines: ajka 216/66/45, ajka_ext 81/13/19, bakony2 118/19/23, papa 120/40/16, veszprem 166/38/69; five back roads agree with Street View | done |
| B, B2, 13 | faster and lighter | drawn at once, with the far files (cpuload.py + farload.py), v102 -> v103: Ajka 5127 -> 3484 draws, 26.2 -> 14.8 M triangles; Veszprem 4338 -> 3349, 26.6 -> 18.8; Papa 3642 -> 2579, 23.6 -> 9.9; Zirc 3527 -> 2628, 21.9 -> 8.5. The files grew: kn5s 5947 MB (v101 5701, v102 5766), so memory use is NOT lower | done, not tried in the game |
| C, D, 11, 12 | leftovers | in a lane, installed -> v103: ajka 41 -> 31, ajka_ext 2 -> 0, bakony2 9 -> 2, papa 19 -> 6, veszprem 20 -> 18 (with twice the streets), none of them in the way; signs on the asphalt 6 -> 4; bridge over 8229 7 m; AI lines 0 points off the ground; 1225 start places all on road | done, rest below |

"""+s[b:]
s=s.rstrip('\n')+"""
- 15:05 összevont térkép kész, 15:22 az ellenőrzések hiba nélkül lefutottak (chain_b.done).
- 15:22-15:33 második levétel (offroad2.py: aszfalt is vágható, busmegálló tolható): (32491,-3399) kerékpárút 207 m-en, (31309,126), (5337,-862), ajkai busmegálló (4834,-711) 1.3 m-rel beljebb. A (9034,-2128) korlát vége 10 cm-re az úttest szélén maradt.
- 15:46 A felhasználó vezetési naplójában szereplő hullám a 73129-esen (3090,-4124): a program 5.5 m-rel lesüllyesztette az utat az üzemi út hídja alá (trackcfg underpasses, v67 óta; a felhasználó csak a hidat kérte). Utcakép: 238 / 234 / 229 m, vagyis az út a terepen fut.
  Javítva a KÉSZ fájlokban (lift.py: a híd és környéke felemelve, 48 háló; ajka, far_ground, far_groundskin). hid_73129_elotte_utana.jpg. A forrásban MÉG NEM: ajka következő építése előtt trackcfg: underpasses -> raise=True, clearance ~6.5, reach 160, különben visszajön.
- 16:11 Két hegyi rajthely (20 Úrkút, 23 Csesznek) kimaradt, mert az út a légifotó szerint 2-3.5 m-rel odébb került; spots.py most az út közepéhez igazít (régi: bridges/bak103/spots.py.0). Mind a 10 megvan, 49 kiosztás.

## H. Következő építésre (v104)
- trackcfg underpasses (fent). Ugyanez a hiba vasúti hídnál: Kislőd, Veszprémi utca (73121) (11607,4498): 5 m-rel mélyebb, mint a valóság (utcakép 297 m); a síneket kellene töltésre emelni (bridges_auto). (3970,-2062) szervizút ugyanígy.
- Meredek: (25892,14262) Zirc mellett 15 %, (27599,-4761) szervizút 13 %. 82 észak és 8301 Zirc mellett a magasság (G).
- Az út menti fűcsíkok távolsághatára (~0.9 M háromszög). Memória: a kn5-ök 181 MB-tal nagyobbak a v102-nél.
"""
open(p,'w',encoding='utf8',newline='\n').write(s)
h=open('HANDOFF.md',encoding='utf8').read().rstrip('\n')+"""

**2026-12-23 16:20: v103 BUILT AND CHECKED, NOT INSTALLED** (map-build-2). Folder to install: `out_merged/ajka_bakony_v103_draw` (551 files, new: far_ground.kn5), single meshes `out_merged/ajka_bakony_v103`. Proof table and leftovers: `bridges/v103/LISTA.md` (table, G, H). Installing needs the user's own yes.
Not tried in the game: far ground (lodIn / lodOut), larger joined meshes, collision ground.
The finished files hold three things the sources do not: the bus station signs of Ajka and Papa (bustex.py; the code is right for the next build), the 73129 bridge (`bridges/v103/lift.py`; trackcfg `underpasses` must be changed to raise=True before Ajka is built again) and the second round of clearing (`offroad2.py`, `offroad_spots2.json`).
"""
open('HANDOFF.md','w',encoding='utf8',newline='\n').write(h)
