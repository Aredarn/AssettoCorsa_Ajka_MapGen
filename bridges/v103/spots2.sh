#!/bin/bash
# a second round of taking things off the road (ajka, veszprem): what offroad.py could not do on 2026-12-23. New triangle lists -> offroad2.py -> check -> the two files of the joined map again
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac || exit 1; . bridges/v101/wait_game.sh; P=../5.3/python/bin/python.exe; V=bridges/v103; O=bridges/v101; W=out_merged/ajka_bakony_v103; X=out_merged/ajka_bakony_v103_draw
mvr() { for z in $(seq 1 60); do mv -f "$1" "$2" 2>/dev/null && return 0; sleep 10; done; return 1; }      # (another check may be reading the file)
stop() { echo "STOPPED: $*"; echo "STOPPED $*" > $V/spots2.done; exit 1; }; rm -f $V/spots2.done
for q in ajka:ajka_devecser veszprem:veszprem_region; do r=${q%%:*}; k=${q##*:}_scenery.kn5
  chk tri2_$r 5000 $P -X utf8 $O/onroad_t.py $V/check2_$r.txt --tri $V/tri2_$r.npz --ref out_$r/onroad_ref.npz $W/$k > $V/check2_$r.log 2>&1; grep -q '^ON ROAD' $V/check2_$r.log || stop "check $r"
  chk offroad2 5000 $P -X utf8 $V/offroad2.py $W/_off.tmp $W/$k $V/tri2_$r.npz $V/offroad_spots2.json $r > $V/offroad2_$r.txt 2>&1 && [ -s $W/_off.tmp ] || stop "offroad2 $r"
  cat $V/offroad2_$r.txt | cut -c1-250; [ "$(stat -c %h $W/$k)" = 1 ] || stop "$W/$k is linked"
  chk draw 6000 $P -X utf8 $V/drawmerge3.py $X/_d.tmp $W/_off.tmp > $V/draw_two.txt 2>&1 || stop "drawmerge $r"; grep 'drawn meshes' $V/draw_two.txt | cut -c1-250
  for t in 1 2 3; do chk terrlod 6000 $P -X utf8 $V/terrlod.py cut $X/_t.tmp $X/_d.tmp $V/far/land2_${k%%_scenery*}.npz > $V/terr_two.txt 2>&1 && break; [ $t = 3 ] && stop "terrlod $r"; done; grep 'two versions' $V/terr_two.txt | cut -c1-250
  mvr $W/_off.tmp $W/$k && mvr $X/_t.tmp $X/$k && rm -f $X/_d.tmp || stop "move $r"
done
echo OK > $V/spots2.done; echo end
