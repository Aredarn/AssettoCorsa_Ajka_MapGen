import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read(); i = s.index("## 10. Hidak")
s = s[:i] + """## 10. Hidak (2026-12-21 este: dobozpróbákban kész, a teljes build még nem indult el)
Képek: `v101_hidak/` ebben a mappában. Előtte–utána: `hidak_elotte_utana.jpg`. Rózsaszín ég = a dobozpróbában nincs háttér, ez normális.
- **Burger King (bk101b)**: a kör önmaga fölött megy át. A felső ág 5,7 m-rel feljebb került, 76 m-es híd, 3 pillér, alatta 5,2 m hely.
  - A hegyes kupacok oka: az úthálózat talajpontjai a híd magasságát vették át. Most a valódi talajon vannak.
  - Az egymásra csúszott táblák szétváltak, az ugyanott kétszer szereplők közül egy marad.
- **Márkó (mk101)**: a 8-as hídja 2,6 m-rel magasabb, a 8313 fölött 6,54 és 6,26 m (6,15 kell). Eltűnt a lépcső és a hídvégi aszfaltfal, a rézsű füves.
- **8-as Veszprém előtt**: a széles füves sávban sehol nincs betonkorlát (516 m volt a próbában, most 0), végig szalagkorlát. Ajkától keletre, a 2x2 sáv elején marad a beton (azt a dobozt ezután nem futtattam újra).
- **Körgyűrű (ring101, r73)**: v100-ban ezek a hidak nem voltak meg.
  - 73-as út (984916363): a déli körforgalom 2,6 m-rel feljebb jött a híd felőli oldalán, a lejtő 19,2 % helyett legfeljebb 9,6 %.
  - 8-as a Séd és a kerékpárút fölött (175070993): híd pillérrel, a kerékpárút alatta megy át.
  - 857518526 és 1011735613 (a 8-as keleti csomópontja), 225999343 (földút a 8-as fölött): rendben.
  - 166080753 (830-as a Séd fölött) csak 7 m, átereszként marad.
- **Városlőd, vasút a 8-as alatt (va101)**: földkupac állt a síneken a híd alatt, már a v100-ban is. Javítva az összes vasúti bevágásra (`railway.clear_bed`).
- **Herend (he101)**: a híd ugyanaz, mint a v100-ban. Minden hídon eltűntek a sötét-világos csíkok a hídoldalról.
- **Házak (city1c)**: 5020 épület (a javítás előtti próbában 4906), 114 ház eleje levágva az út mentén.
- Mentések: `bridges/bak101/*.v101br*`. Új kód: `bridges_auto.over_loop / ring_up`, `railway.clear_bed`, `detail_build.on_deck / board_spot`.
- Amit doboz nem mutat meg: a régiók határa, a teljes pálya FPS-e és a memória. Ezeket a chain.sh ellenőrzései és a játék mutatja meg.
"""
open(p, "w", encoding="utf-8").write(s); print("ok")
