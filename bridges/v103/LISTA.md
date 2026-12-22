# v103 list (collected; NOTHING is started, the user says when)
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
- 2026-12-22, tools: long builds look for a running game only before they start; they should also pause while running (bench/pause_for_game.ps1 does it from outside today).

## B2. Performance list from perf-bench (2026-12-22 19:25; estimates, a test track must prove them; details at the end of bench/JELENTES.md)
Ajka centre, processor: 1) small things within 5 km (wires, signs, walls, metal) in larger groups 1657 -> 916 draws, 0.8-1.1 ms; 2) grass ground beyond 5 km in larger pieces 671 -> 209, 0.2-0.5 ms;
3) small things drawn at any distance (signal lamps, posts) joined 381 -> 34, 0.2-0.4 ms. Estimate: ~128 -> 150-165 FPS alone, 110 -> 127-140 online. 2 and 3 first (least risk, help everywhere).
Graphics card on road 8 and in woods: CSP grass and 8x MSAA suspected, not measured.
