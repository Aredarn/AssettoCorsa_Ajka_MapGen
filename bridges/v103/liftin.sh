#!/bin/bash
# the lifted 73129 bridge (lift.py) into the finished map: ajka's file again (joined meshes, two grounds), the far files, AI lines, checks
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac || exit 1; . bridges/v101/wait_game.sh; P=../5.3/python/bin/python.exe; V=bridges/v103; W=out_merged/ajka_bakony_v103; X=out_merged/ajka_bakony_v103_draw; T=out_merged/_lift_t; k=ajka_devecser_scenery.kn5
mvr() { for z in $(seq 1 60); do mv -f "$1" "$2" 2>/dev/null && return 0; sleep 10; done; return 1; }
stop() { echo "STOPPED: $*"; echo "STOPPED $*" > $V/liftin.done; exit 1; }; rm -f $V/liftin.done
[ "$(stat -c %s $T/$k)" = "$(stat -c %s $W/$k)" ] || stop "size"
chk draw 6000 $P -X utf8 $V/drawmerge3.py $X/_d.tmp $T/$k > $V/draw_two.txt 2>&1 || stop drawmerge; grep 'drawn meshes' $V/draw_two.txt | cut -c1-250
for t in 1 2 3; do chk terrlod 6000 $P -X utf8 $V/terrlod.py cut $X/_t.tmp $X/_d.tmp $V/far/land2_ajka_devecser.npz > $V/terr_two.txt 2>&1 && break; [ $t = 3 ] && stop terrlod; done; grep 'two versions' $V/terr_two.txt | cut -c1-250
mvr $T/$k $W/$k && mvr $X/_t.tmp $X/$k && mvr $T/far_groundskin.kn5 $X/far_groundskin.kn5 && mvr $T/far_ground.kn5 $X/far_ground.kn5 && rm -f $X/_d.tmp || stop move
cp $X/far_groundskin.kn5 $W/_g.tmp && mvr $W/_g.tmp $W/far_groundskin.kn5; rmdir $T
for d in $W $X; do chk snap 5000 $P -X utf8 snap_lines.py $d $d > $V/snap_$(basename $d).txt 2>&1 || stop "snap $d"; chk snap 5000 $P -X utf8 snap_lines.py $d --check 2>&1 | grep '^ai '; done
chk spots 4000 $P -W ignore -X utf8 spots.py check $X > $V/check_spots.txt 2>&1; echo "spots $(grep -c ': OK' $V/check_spots.txt) OK"
chk onroad 5000 $P -X utf8 bridges/v101/onroad.py $V/check3_ajka.txt --ref out_ajka/onroad_ref.npz $W/$k > $V/check3_ajka.log 2>&1; grep '^ON ROAD' $V/check3_ajka.log
$P -X utf8 bridges/v101/whole.py $X < /dev/null | tail -10
echo OK > $V/liftin.done; echo end
