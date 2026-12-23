# v103 list. INSTALLED 2026-12-23 17:00 (the user: "Igen, telepítsd"). STARTED 2026-12-22 19:50 on the user's word: "kezd majd a v103at is és ne felejtsd el miket írtam arról"
Opened 2026-12-22 16:25. Source: the user's feedback after ~95 minutes of driving v101, nearly the whole map. Everything that comes up from now on for v102 but is not in its running build also goes here.

## A. The user's points (their words)
1. "Sok helyen egyenesben random S kanyarok vannak" (random S bends in straights)
   Measured: `bridges/v103/sbend_missing.txt`: 414 places in the OSM lines where a nearly straight 200 m swings > 0.9 m to both sides. That is the SOURCE line, not the built road, and includes real bends:
   a candidate list, not a fault list. To do: compare the built centre line with the aerial picture, straighten only what is straight in reality. Also check shifts made by our own code (lane / width tapers, dual, touge).
2. "8ason sok helyen (Városlőd felfele főleg) fel le megy a talaj ami nem indokolt" (road 8 goes up and down, mostly uphill at Városlőd)
   Measured from the drive log (`bridges/v103/bumps.txt`): road 8 at Varoslod 7 of 7 windows of 400 m swing, worst 5.0 m at x 11946 z -4921; Kislod 6 of 11, worst 5.9 m at x 9193 z -4805; x 10177 z -4960; x 6044 z -3313.
   Next: 83 at Farkasgyepu (8389, -11004), 7309 at Halimba (4771, 8789), 73129 (3072, 4114), 83114 (13959, -8007). Real hills are in these numbers too: compare with the LiDAR ground (bridges/v102/prof.py).
   Likely remedy: mainroads.py (v102, Veszprem only so far) for the other regions' main roads.
3. "Szalagkorlátok sok helyen nincsenek ahol kellenének" (guard rails missing where needed)
   No places given. Seen: v102's Veszprem build log says "0 surveyed guardrail runs" from Mapillary. To do: find out why, and rule-based rails (embankment, bridge approach, outer side of bends on main roads).
4. "Veszprém teljes egészében legyen meg, a keleti összekötő szakasz is ami az aréna mögött van (körforgalmak)" (ALL of Veszprém, with the eastern link behind the arena, roundabouts)
   Measured (v101 kn5 against OSM, box x 27500..35500, z -4500..4500): no asphalt under 52 km residential, 13.5 unclassified, 11.7 tertiary, 4.0 secondary, 4.6 primary. Spot-checked: only grass under Jutasi ut, Munkacsy, Cholnoky.
   The link = 8229 with its roundabouts (33295, -495), (33457, -86), up to 82 at (33145, -1171). Also Jutasi ut, Munkacsy, Haszkovo, Cholnoky, Cserepes, Stadion, Almadi ut, Martirok utja, Aradi vertanuk, 7217; 8 east and 73 south
   out of town. Cause: veszprem_cfg builds only the corridor of veszprem_corridor.json. The running v102 build uses the same corridor, so it is NOT in v102.
   Watch: triangles, CPU load in town (see 6), RAM of the build.
5. "textúrák több helyen túl jók, több helyen nem felfestéses a vlóságban (főleg hátsó utakon)" (surfaces too new in places; painted lines where reality has none, mostly back roads)
   To do: older asphalt and no centre / edge lines on back roads. Lines only where OSM lane_markings, class or Street View (looking only) support them. No places given.

## B. Performance (bench/JELENTES.md, same drive)
6. Ajka centre 104-112 FPS online with 12 cars (144-156 before): processor. Join near objects further. Cause not separated yet: online / car.
7. Woods (83 at Farkasgyepu, SE of Ajka) 92-132 FPS: graphics card at 99 %. Lighter trees behind the first row; gain not measured.

## C. Carried over
8. HANDOFF.md "LIST FOR THE NEXT BUILD" points 1-9 for ajka, ajka_ext, bakony2, papa (v102 only rebuilds Veszprem).
9. v102's rules (mainroads, signplan, houses clipped at the outline, rails open at side roads) for the other four regions.
10. Whatever v102 leaves open: add below, with date and place.

## D. New from v102
Places here are map x, y (north = plus); game z = -y.
- 2026-12-22, point 4 checked: v102 does NOT cover the 8229 link. Of its ~2220 m only ~800 m lies in the corridor: the junction with road 8 round (33440, 150) and the north end round (33190, 1130). The middle stays grass, so the stubs end in the grass there. Jutasi ut ~1620 of 4210 m, Cholnoky ~100 of 2010 m, Munkacsy 0 (geometry only: corridor lines 70 m wide + its circles against OSM).
- 2026-12-22, ring, first ~190 m from (31019, -2880): 1+1 lanes in reality, v102 has 2+2 there.
- 2026-12-22, steep town streets left as in v101 (ground, not a jump): Huszar utca 25 % (30129, -298), Harmat utca 19 % (30353, -573), Bela utca 12 % (30130, -274). Not compared with Street View yet.
- 2026-12-22, invisible ground against falling through (far_groundskin.kn5, all five regions): measured, not driven yet. Try it at (31136, -1860). It adds ~7 % collision triangles, so watch the processor time (see 6).
- 2026-12-22, thin slivers of grass 1-3 cm high on the asphalt: 264 places, 150 m2 in the Veszprem file (v101: 288 / 162), many round (27720..27790, 640..670) and (25170..25210, 1900). Not felt much, but visible. List: bridges/v102/check_onroad_veszprem.txt, rows "ground".
- 2026-12-22, small things still in a lane in Veszprem, all below 6 m2: lawn (30811, -944), house corner 2.4 m up (28567, -5175), wall (30313, 139), eaves 3-4 m up (29137, 1211), (31462, -632), (30794, -662).
- 2026-12-22, bridge (28438, -622): 4.37 m from road to road, as in v101 (a lorry's height; 6 m would be usual). Not compared with Street View.
- 2026-12-22, border Papa / Veszprem: v101's old filling pieces live in Papa's file and stand out of v102's ground on ~1550 m2 of grass more than before (up to 1 m), mostly round (23350..23390, 8327) and (23544, 8461); no road touched. Goes away when Papa is built again.
- 2026-12-22, bridge of road 8 over 8229 (33441, 137): 3.0 m from road to road in the installed v102 (v101 6.2, reality ~7). FIXED in the data and tried on a test box (6.8-7.1 m); it comes by itself with the next Veszprem build.
- 2026-12-22, MOL station (32460, -204): the shop stands on the service road, 24 m2, as in v101 (my v102 note said it was gone: wrong).
- 2026-12-22, tools: long builds look for a running game only before they start; they should also pause while running (bench/pause_for_game.ps1 does it from outside today).

- 2026-12-22 21:00, from section-builder: road 71 in Balatonfured (30104, -16520), the two one-way lines had heights 0.54 m apart, a ridge down the middle. FIXED in mainroads.py (_twins), tried without a build: 0.02 m apart; also acts on 14 km of twin lanes round Veszprem.
- 2026-12-22 21:00, narrow strips of ground between two regions keep no far version (terrlod.py): drawn at any distance as before.
- 2026-12-22 21:00, the ground model has no data north of the county: road heights are not corrected there (82 north of Bakonyszentkiraly).

## B2. Performance list from perf-bench (2026-12-22 19:25; estimates, a test track must prove them; details at the end of bench/JELENTES.md)
Ajka centre, processor: 1) small things within 5 km (wires, signs, walls, metal) in larger groups 1657 -> 916 draws, 0.8-1.1 ms; 2) grass ground beyond 5 km in larger pieces 671 -> 209, 0.2-0.5 ms;
3) small things drawn at any distance (signal lamps, posts) joined 381 -> 34, 0.2-0.4 ms. Estimate: ~128 -> 150-165 FPS alone, 110 -> 127-140 online. 2 and 3 first (least risk, help everywhere).
Graphics card on road 8 and in woods: CSP grass and 8x MSAA suspected, not measured.

## E. Added at the start (2026-12-22 19:50)
11. The road 8 bridge over 8229 on the eastern bypass (33441, 137): 3.0 m in v102, the fix is tried on box vb8229 (6.8-7.1 m).
12. The 20 places left in lanes in v102 (bridges/v102/check_onroad_veszprem.txt), most of them at that bridge.
13. SLIMMING, needed for the whole of Veszprem now and for joining the Balaton map later. Measured in v101: video memory 9.4-10.2 of 11 GB, the game's private memory ~18.5 GB on a 16 GB PC, stutters when free RAM runs out
    (468 ms at Magyarpolany with 0.1 GB free), ajka_devecser_scenery.kn5 2.1 GB. Lighter far ground, lighter trees behind the first row, no visible loss near the road. Target: v103 with all of Veszprem is not heavier than v101.

## Check table (filled in before v103 is called done; every line with a measurement or a picture)
| # | user's point | proof (finished files, 2026-12-23) | state |
|---|---|---|---|
| 1 | no random S bends in straights | built road, all five regions (check_built.txt, bcount.py): v102 453 of 2909 straight 200 m pieces swing (15.6 %), v103 17 of 4014 (0.4 %, worst +-0.8 m at (613,-9921)); two places over the aerial photo (aerchk.py): v103 lies on the road, v102 beside it | done |
| 2 | road 8 even, Varoslod uphill first | road 8, 9.6 km Kislod - Varoslod against ~15 photo drives (r8final3.py): median 0.16 m, 90 % 0.86 m (v102 0.71 / 3.25); seven Street View points -0.7..+1.5 m (v102 down to -8.0); steepest Varoslod 5.7 % (7.9), Kislod 5.3 % (10.9), 83 Farkasgyepu 6.8 % (11.6), 7309 Halimba 7.2 % (8.3), 73129 5.7 % (13.6, see G 15:46); bumpcmp.txt; 8as_magassag_kesz.png | done |
| 3 | guard rails where needed | from photos / by rule, m: ajka 11103 / 758 + median 2839, ajka_ext 4354 / 211, bakony2 1774 / 5148 + 7132, papa 4176 / 1678, veszprem 2627 / 1197 + 10567; v102 had none from photos | done |
| 4 | ALL of Veszprem, eastern link with its roundabouts | miss103.py: every street of the town has asphalt, only roads beyond the edge of the map are open (veszprem_utak_kesz.png); link, three roundabouts, bridge: v103_veszprem.jpg | done |
| 5 | back roads older, no paint where none in reality | km without lines / centre line only / all lines: ajka 216/66/45, ajka_ext 81/13/19, bakony2 118/19/23, papa 120/40/16, veszprem 166/38/69; five back roads agree with Street View | done |
| B, B2, 13 | faster and lighter | drawn at once, with the far files (cpuload.py + farload.py), v102 -> v103: Ajka 5127 -> 3484 draws, 26.2 -> 14.8 M triangles; Veszprem 4338 -> 3349, 26.6 -> 18.8; Papa 3642 -> 2579, 23.6 -> 9.9; Zirc 3527 -> 2628, 21.9 -> 8.5. The files grew: kn5s 5947 MB (v101 5701, v102 5766), so memory use is NOT lower | done, not tried in the game |
| C, D, 11, 12 | leftovers | in a lane, installed -> v103: ajka 41 -> 31, ajka_ext 2 -> 0, bakony2 9 -> 2, papa 19 -> 6, veszprem 20 -> 18 (with twice the streets), none of them in the way; signs on the asphalt 6 -> 4; bridge over 8229 7 m; AI lines 0 points off the ground; 1225 start places all on road | done, rest below |

## G. Teljes építés (2026-12-23)
- Az öt terület hiba nélkül kész: ajka 00:56, ajka_ext 02:06, bakony2 03:06, papa 04:05, veszprem 05:43 (0 kihagyott, 0 Traceback).
- 06:08 memóriahiba a határok foltozásánál (ajka_ext). Javítva: seam_fill.py kevesebb memóriával dolgozik (6499 → 2336 MB, addpatch_lm.py --test: ugyanaz az eredmény), chain.sh: ok_rim és ok_pat_* lépések, hogy ne ismételje a kész részt. Régi fájlok: bridges/bak103/*.0
- Útmagasság az utcaképhez mérve (hat.py, bigdz.py): 82 Cuha-völgy 0.1 m, veszprémi völgyhíd 0.9, 82 Csesznek 1.6, Déli útgyűrű 1.7, 82 (33564,2809) 0.2 m. ELTÉR: 82 észak (27312,29963) 2-2.9 m, 8301 Zirc mellett (26113,14139) 1.3-8.0 m alacsonyabb, mint az utcakép (v102-ben 2.7-10.4; a kiinduló talajadat is alacsonyabb ott). Maradék későbbre.
- Pápa határa: KÉSZ 08:40 (6 lyuk, 3459 m2, 0 cella lóg ki; 311 mp, legfeljebb 2230 MB). A lánc foltozása (addpatch_lm.py) pápát üresnek olvasta (v102-es kivétel), az első javított próba 6149 MB-nál elfogyott (a Veszprém köré tett foltok is határnak számítottak); most a foltok csak talajnak számítanak ('#rim'). Külön futás volt: papafix.sh, papafix.txt.
- Utak melletti kis lyukak (holefill): 128 befoltozva (543 m2), 81 maradt (186 m2); 2 óra 1 perc.
- Képek a kész veszprem kn5-ből (bridges/v101/k_*.jpg): 8229 + három körforgalom + híd jó. A híd alatti rövid szakaszon nincs felezővonal; a körforgalmak közepén magas fák (a légifotóról).
- 09:40 ÁTNÉZÉS az összerakott öt terület útjain (onroad_t.py, spotcmp.py; steep_asph.py = felálló aszfalt; képek k_, m*, n*, p*, q*, r*, s* sheet.jpg):
  - HIBA, javítva a kódban (mainroads.py, blend): a körút mellett a fotókból mért magasság kétszer számított; 82-es, híd vége (32884,-151): 2 m-es aszfaltkupac, és (32715,-153): 0.65 m púp. Próbadoboz vb82: eltűnt.
  - HIBA, javítva (mainroads.slips): körforgalom vagy főút mellett futó felhajtó ferdén állt: 73-as körforgalom (31716,-2638) 1.3 m, 8313 a 8-asnál (22853,1689) 1.2 m. Próbadobozok vb82b, vb82c, vb8313.
  - Buszállomás felirata: Ajkán és Pápán is "Zirc, autóbusz-állomás" volt (v102-ig mindig). Kód: detail_textures.busstation_text; a kész ajka és papa kn5-ben a kép kicserélve (bustex.py).
  - Sávban maradt tárgyak a levétel előtt (v102/v101 kész térkép): ajka 47 (41), ajka_ext 0 (2), bakony2 2 (9), papa 7 (19), veszprem 30 (20, de fél város). Az újak közül ami útban van: mkspots.py.
  - Maradék: a cseszneki várkapu széle egy magánúton (28055,27755), házsarkok keskeny utcákban (28519,-5219), (28426,-4998); a (32491,-3399) mellékúton a kerékpárút 207 m-en a sávra lóg (a kilógó rész lekerül).
  - bakony2 és veszprem újra épül (revesz.sh), a másik három kész marad.
- 14:25 ÚJRAÉPÍTÉS KÉSZ (bakony2 11:26, veszprem 13:01, 0 kihagyott, 0 Traceback), a kész fájlokban mérve (prof_new.txt):
  - 82-es, körúti híd vége (32890,-174): 122.82 → 121.61, a mellette futó út 121.6-121.9; (32715,-153): 116.73 → 115.99, a mellette futó út 115.95. Púp nincs.
  - 73-as körforgalom (31719,-2637): a kerülő sáv 140.47 → 139.08, a gyűrű 139.08. 8313 a 8-asnál (22853,1689): 169.15 → 168.11, az út mellette 167.9-168.3.
  - A rámpák emelésének oka is javítva: bridges_auto egyforma méterrel emelte a felhajtókat, és rögzítette; a slips() most a rögzített pontokat és a végeket is igazítja.
  - (33706,187), (31395,-928), (31726,-2569): a számolásban gyanús volt, a kész fájlban sima.
  - Határok: 0 cella lóg ki. Lyukak: 42 befoltozva (128 m2), 54 maradt (125 m2) ebben a két részben.
  - Új, apró: kerékpárút meredek oldala a Jutasi út mellett (31386,-498), 12 m2; nem úttest. Maradék.
- 14:57 megállás a talaj két változatánál (terrlod.py, Ajka: elfogyott a memória). Javítva: egymillió háromszögenként számol, a kész táblákat elengedi (ajka_ext-en ugyanaz a kn5 bájtra, 1207 → 735 MB); régi: bridges/bak103/terrlod.py.0. Újraindítva 14:59.
- Maradék (sebesség): az út menti keskeny fűcsíkok bármilyen távolról rajzolódnak (ajka_ext 0.66 M háromszög, a többi együtt ~0.2 M); 3000 m-es határt kaphatnának, mint a padka.
- 15:05 összevont térkép kész, 15:22 az ellenőrzések hiba nélkül lefutottak (chain_b.done).
- 15:22-15:33 második levétel (offroad2.py: aszfalt is vágható, busmegálló tolható): (32491,-3399) kerékpárút 207 m-en, (31309,126), (5337,-862), ajkai busmegálló (4834,-711) 1.3 m-rel beljebb. A (9034,-2128) korlát vége 10 cm-re az úttest szélén maradt.
- 15:46 A felhasználó vezetési naplójában szereplő hullám a 73129-esen (3090,-4124): a program 5.5 m-rel lesüllyesztette az utat az üzemi út hídja alá (trackcfg underpasses, v67 óta; a felhasználó csak a hidat kérte). Utcakép: 238 / 234 / 229 m, vagyis az út a terepen fut.
  Javítva a KÉSZ fájlokban (lift.py: a híd és környéke felemelve, 48 háló; ajka, far_ground, far_groundskin). hid_73129_elotte_utana.jpg. A forrásban azóta átírva, de nem próbálva (H). Ajka következő építése előtt próbadoboz kell.
- 16:11 Két hegyi rajthely (20 Úrkút, 23 Csesznek) kimaradt, mert az út a légifotó szerint 2-3.5 m-rel odébb került; spots.py most az út közepéhez igazít (régi: bridges/bak103/spots.py.0). Mind a 10 megvan, 49 kiosztás.

## H. Következő építésre (v104)
- trackcfg underpasses (fent): ÁTÍRVA 2026-12-23 (raise=True, clearance 6.4, reach 160; régi: bridges/bak103/trackcfg.py.0), próbadobozon MÉG NEM próbálva: Ajka építése előtt doboz (2850,-4350,3350,-3900). Ugyanez a hiba vasúti hídnál: Kislőd, Veszprémi utca (73121) (11607,4498): 5 m-rel mélyebb, mint a valóság (utcakép 297 m); a síneket kellene töltésre emelni (bridges_auto). (3970,-2062) szervizút ugyanígy.
- Meredek: (25892,14262) Zirc mellett 15 %, (27599,-4761) szervizút 13 %. 82 észak és 8301 Zirc mellett a magasság (G).
- Az út menti fűcsíkok távolsághatára (~0.9 M háromszög). Memória: a kn5-ök 181 MB-tal nagyobbak a v102-nél.
