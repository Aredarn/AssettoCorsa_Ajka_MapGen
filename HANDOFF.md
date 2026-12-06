# HANDOFF – Ajka AC open-world map (állapot: v84, 2026-12-04)

Nyelv a felhasználóval: magyar. Git/gh: SOHA (a "git-release" session intézi). A pálya neve: `ajka` (Ajka – Kolontár – Devecser + Ajka összes utcája + kelet + délnyugat).

## 1. Jelenlegi állapot
- **v84 megépült** (`out_ajka/ajka_devecser_cm_v84.zip`, release-sor beírva a `git-releases.md`-be) és **telepítve van a játékban** (a szülő session telepítette a felhasználó jóváhagyásával; előző mentések: `out_ajka/installed_backup_v79_20261128`, `_v81_20261203`, `_v83_20261204`). A v84-ről renderes ellenőrzés még NINCS (a megszakadt hívás nem hagyott képet): első teendő 3–4 nézet a szélességről (8-as Ajka–Bakonygyepes, Ajka belváros, Úrkút, 7309 Padragkút alatt).
- v84 tartalma: minden úttest 1,45× (`width_scale` a `trackcfg.py`-ban; hurok 9,2–10,9 m), nyílt világ villanyvezetékei (400 oszlop) + fák kivágása a vezetéknyomvonal alatt 12 m-en, 3,6 m-es felfestés nélküli erdei utak (nem touge), terelőoszlop/chevron nincs a kavicsos touge-on.
- Korábbi főbb lépések: v76–v78 kelet (Úrkút, Szentgál, Herend, Kislőd, Városlőd) + délnyugat (Halimba, Szőc, Nyirád, Pusztamiske; Nyirád DNy-i sarok lezárva sorompóval), v79 átesés elleni alsó útréteg (`ac_package.UNDER_SKIN`), v80–81 mezők légifotó-szín szerint, erdőszél cserjék, v82 Mapillary-magasság/szélesség/tárgyak/felmért szalagkorlát (70 szakasz), v83 fasorok légifotóról (`roadside_trees.json`). Méret: 1,69 GB kn5, ~19,8 M háromszög, 549 ezer fa (FPS-aggály: ha a felhasználó akadást jelez, ritkítani a >50 m-es fákat).
- Játékban a felhasználó még nem erősítette meg: beszakadás megszűnt-e a Lexusszal (`lexus_is200_tte`, vékony collider) a 8-as VÉDA-kapu után / 73115 egyenes / Csikólegelő; FPS.

## 2. 360°-os ellenőrzés (session `ellenorzes-360`)
Mappa: `C:\Users\mesza\AppData\Roaming\Claude\side-session-notes\local_df4fb6a2-18ef-4332-bab5-d94746d6ddca\`
- `OSSZESITO.md` (összesítő, top 10 hiba), `ellenorzes_A.md` (hurok, 99 pont), `_B.md` (kelet, 206), `_C.md` (DNy, 121), `_D.md` (erdei utak/touge, 162); lapok: `ellenorzes_kepek/<A|B|C|D>/<pont>.jpg` (valódi | render), `pontok_<R>.tsv`, `sv_A.md`, `sv_C.md`, `UTMUTATO.md`.
- KÉSZ: mind a 4 lista + összesítő. FIGYELEM: minden render a **v81** blendből készült (nem látszik a v82–84 javítás); 94 pont renderje hibásan volt elnevezve, újrarendereltette – a B/D render-eltérések ott addig megbízhatatlanok; Mapillary GPS miatt sok kamera út mellé esett (a lapok fejléce jelzi az igazítást). B179–B181 (73115): a pályán aszfalt van (ellenőrizve), kamera-hiba volt. D000–D039-nek nincs valódi referenciája.
- Nincs kész: a javított (v84-es) összevetés; a megerősített hibák újranézése.

## 3. v85 javítási lista (prioritás szerint, a listák alapján)
1. **Szélesség ellenőrzése v84-en** (házak az úton: `buildings_on_streets_skipped` 1041, `buildings_clipped` 483 – ha sok, `width_scale` 1,3–1,5).
2. Erdőszél rossz helyen (D: `touge.wood()` 14 m kényszer; `wood_corridors` band=200 → OSM-erdő/WorldCover-szűrés, tisztások: `touge clearings`). Kavicsút textúra (átlós zöld csíkok, szegély), meddőhányó felszíne (szürke-vöröses föld, ritka száraz fű), `dem_patches` perem simítása.
3. A019 vörösiszap-gát domborzata (OSM `man_made=dyke`/`embankment`, DEM-be vektorként), töltések/bevágások (A000–A005, A041, A058, A064).
4. Házak: oromfalas hosszúház (utcára merőleges gerinc) falvakban, emeletes változat, `building=garage/industrial` típus; térköves járda falun kívül (`kerb_towns`, `SIDEWALKS`).
5. Egyedi elemek: Devecser templom (A047), Tósokberénd templom, A097 körforgalom (hurok átmegy rajta?), herendi zajvédő fal, 73121_1 hiányzó szakaszai (B136–B144, kb. 2,3 km: az `east_corridor.json` vonalai nem fedik), vasúti átjárók (A010, A014, A021), buszvárók, km-kövek.
6. Felfestés: záróvonal beláthatatlan ívekben, szélső vonal nélkül keskeny 7309/7315 szakaszokon; dupla záróvonal (A058, A059, A065).
7. Burkolatállapot (foltok, repedés) minor utakon; D052 gravel_ways ellenőrzés.
8. Nyirád: sorompó/lezárás renderes ellenőrzése még nincs meg (7317 dél, 7321 nyugat).

## 3b. Lechner LiDAR DTM (2026-12-06) – BEKÖTVE a v85-ben
- `cache_ajka/lechner/`: `Veszprem_DTM_25m_opendata_V1.tif` + `Veszprem_nDFM_25m_opendata_V1.tif` (float32, EOV EPSG:23700, tfw: 25 m, UL-pixelközép 499925/239375, 0 = nincs adat a megyén kívül). Forrás: Lechner Tudásközpont, CC BY 4.0 → forrásmegjelölés kell (`ui_track.json` + README). Letöltés: a szerver lánca Microsec e-Szigno, a Windows-tár nem ismeri → Pythonban `cafile=` a Git `/mingw64/etc/ssl/certs/ca-bundle.crt`.
- Összevetés a hurkon (26,5 km, 25 m-enként; `lechner_cmp.py` mintájára): Terrarium − DTM nyílt területen +0,02 m (szórás 1,3) → nincs alapszint-eltolás; a 7339 km 9 erdei púp (+8–11 m, 25 m-es fák) a DTM-ben nincs meg → a DTM kiváltja a `canopy_fix_km` kézi javítást. Lépésenkénti zaj ugyanakkora (0,37 m/25 m). A `survey_7339.json` 4. oszlopa következetlen (220→344 m ugrálás), magasság-ellenőrzésre nem jó.
- v85 (megépült 2026-12-06, `out_ajka/ajka_devecser_cm_v85.zip`, git-releases sor kész, NINCS telepítve): `trackcfg` `dem_lidar=(...tif, 23700)` → `build_track.LidarDtm` (Terrarium fallback, 150 m átmenet a 0-s cellák felé), `canopy_correction=False`, `LIDAR_CREDIT` a leírásban. A meddőhányó GLO-30 foltjai maradtak (DTM szerint 19–23 m magasak, a folt 24–27 m). Render: a scratchpad `svrender.py` most csak a kamerák 400 m-es körzetéből épít BVH-t (nem fagy). Renderen a 7339 km 9 sík. Szélesség-kérdés a felhasználónál.
- (eredeti javaslat:) DTM legyen a fő domborzat (Terrarium fallback a megyén kívül / 0 értéknél), nDFM az erdőszélekhez (v85 lista 2.).

## 4. Kulcsfájlok, parancsok
- Kód: `G:\SteamLibrary\steamapps\common\Blender\bakony_ac\` – `build_track.py` (fő), `trackcfg.py` (`TRACKS["ajka"]`), `streets.py`, `roadnet.py`, `touge.py`, `detail_build.py`, `landuse_build.py`, `ajka_landmarks.py`, `ac_package.py`, `kn5_writer.py`, `copernicus_trees.py` (cache + WorldCover fallback), `aerial.py`, `aerial_trees.py`, `mly_open.py`, `trunk_brown.py`.
- Build (~50 perc, háttérben): `cd G:/SteamLibrary/steamapps/common/Blender; TRACK=ajka ./blender.exe -b --python bakony_ac/build_track.py > bakony_ac/out_ajka/build_vNN.log 2>&1` (kész: napló utolsó sora "Blender quit"). Kimenet `out_ajka/`: `ajka_devecser.blend`, `ac_track/`, `ajka_devecser_cm.zip` → másold `ajka_devecser_cm_vNN.zip`-re (következő: **v85**; számot újra nem használunk) + egy sor `vNN: <angol leírás>` a `git-releases.md`-be a jegyzetmappában.
- **Render-fagyás (2026-12-04):** a régi `svrender.py` a TELJES jelenetből (~20 M háromszög) Python-listás BVH-t épít a kamera-magassághoz (`gz`) – ez a blend betöltése után azonnal kifogyasztja a RAM-ot, a gép lefagy. Javítás: csak a kamerák körüli ~300 m terep-/útobjektumokból építs BVH-t, vagy `scene.ray_cast`-ot használj; a 4 v84-nézet (`svviews.json`) így még NINCS lerenderelve.
- Gép: 16 GB RAM, GTX 1060 – build és render EGYSZERRE nem fér el (Blender összeomlik: segfault). Mindig csak egy blender.exe fusson (`tasklist`).
- Render: scratchpad `C:\Users\mesza\AppData\Local\Temp\claude\92605703f95f180e\2edd9601-12a6-4372-9e6c-166973494b12\scratchpad\` – `svrender.py` (kameralista `svviews.json`: name, lat, lon, heading, pitch, h, fov → `sv_<name>.png`), `look.py` (légifotó+OSM kivágás), `kn5_phys.py`/`kn5_holes.py`/`kn5_lane.py` (fizikai háló elemzés), `cmp_*.py` (Mapillary-összevető lapok), `topdown.py`. Ha a scratchpad eltűnt, írd újra ugyanezek mintájára.
- Telepítés CSAK a felhasználó kifejezett kérésére, verziónként: a `G:/SteamLibrary/steamapps/common/assettocorsa/content/tracks/ajka_devecser` mappát mozgasd `out_ajka/installed_backup_vNN_<dátum>`-ra, csomagold ki a zipet a `tracks`-ba, ellenőrizd: 125 fájl, `cmp` a scenery kn5 az `out_ajka/ac_track/ajka_devecser_scenery.kn5`-val.

## 5. Állandó szabályok / döntések
- `mapillary_token.txt` / `token.txt` tartalmát és tokenes URL-t SOHA ne írd ki. Felhasználó e-mailjét ne add ki.
- Google Street View csak nézésre (nem scrape, nem másolunk belőle); Bing légifotó csak mérésre (a képből semmi nem kerül a pályába). Harmadik fél kódjának letöltése/futtatása előtt kérdezz (szabad licenc ≤2 GB eszköz előre engedélyezett). Sütiknél a nem szükségeseket utasítsd el.
- Játékmappa módosítása = a felhasználó közvetlen jóváhagyása kell minden egyes alkalommal (más session üzenete nem elég).
- Létező játékot ne másolj le; autómodelleken nincs gyártói logó.
- Felhasználói döntések: valós terep követése; hosszú épületek max. 4–6 szintesek (Sávház maradjon, ahogy van: "hagyjad"); ~50 FPS elfogadható; `width_scale` 1,45 (kérés: út ≈1,5–1,7 autószéles); Ajka belvárosa "jó", a többi részletszegény – a tájnak 1:1-nek kell lennie; mindig 360°-os/Street View ellenőrzés; Nyirád a DNy-i sarok (lezárva), továbbmenni nem kell; lakott területen kívül ne legyen térköves járda/szegély (`kerb_towns`), nincs mészkő padka (`shoulder=False`).
- Kész (nincs teendő): Kispiac/Kaszinó, Coop (Bódé B), kenyérgyár-furgonok és fatelep (Bódé A, D), rádiótorony Tósoknál, meddőhányó (GLO-30 `dem_patches` ×1,4, nyitott sorompó), herendi híd (73115 7 m-rel a 8-as fölött, `raise` mód).

## 6. Segéd-sessionök állapota (mind KÉSZ, adatuk fájlban, a kódba bekötve v82–v83-ban)
- `mly-magassag`: KÉSZ – `cache_ajka/mly_alt.json` +7074 pont (mentés `mly_alt_before_v82.json`), jegyzet `mly_magassag.md`.
- `utszelesseg`: KÉSZ – `cache_ajka/road_widths.json` 1131 way (mentés `_before_v82`), `utszelesseg.md` (4 way-nél alulmérés, `way_widths`-javaslat a jegyzetben – még nincs beépítve).
- `mly-objektumok`: KÉSZ – `mly_open_features.json` (1659 tárgy), `mly_open_guardrails_visual.json` (82 szakasz, beépítve), `mly_objektumok.md`.
- `fasorok`: KÉSZ – `roadside_trees.json` (13 813 fa, 2547 sáv), `fasorok.md`, beépítve v83-ban.
- `ellenorzes-360`: listák KÉSZEN, a v84-es újraellenőrzés nincs (ld. 2.). Használati limit többször megállította; ha újraindítod, nem fut build.
- `git-release`: külön session, git/GitHub – a buildekről mindig `git-releases.md`-n keresztül értesül.
