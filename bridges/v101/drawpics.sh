#!/bin/bash
# drawpics.sh: the pictures of drawstep.sh once more (a view had no road under it and the script stopped); then draw.done
cd G:/SteamLibrary/steamapps/common/Blender/bakony_ac || exit 1; R=G:/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101; P=../5.3/python/bin/python.exe; W=out_merged/ajka_bakony_v101; X=out_merged/ajka_bakony_v101_draw; BAD=""
. $V/wait_game.sh
say() { echo "$(date '+%F %T') $*" | tee -a $V/draw.log; }
rm -f $V/draw.done $V/draw_cams.json $V/dA_*.png $V/dB_*.png $V/dC_*.png $V/dD_*.png $V/draw_view_*.txt
view() { game; VIEWS=$R/$V/vsix.json CAMS=$R/$V/draw_cams.json DIR=$1 OUTP=$R/$V/$2 RAD=$3 NOSHADOW=1 bash run_heavy.sh drawview $P $V/guarded.py --most 10000 --log $V/guard_checks.log -- ../blender.exe -b -t 6 --factory-startup -P $V/view2.py >> $V/draw_view_$2.txt 2>&1; }
# site by site (24 views at once: too much for the RAM); the first run of a site finds the cameras
for k in ajka papa vesz zirc dev8 kab; do
  rm -f $V/draw_cams.json; L=${k}_l,${k}_a,${k}_d3,${k}_d8
  ONLY=$L view $W dA_ 450; [ -s $V/draw_cams.json ] || { say "no cameras for $k"; BAD="$BAD; pictures $k"; continue; }
  ONLY=$L view $X dB_ 450
  for e in l d3 d8; do ONLY=${k}_$e LODCAM=${k}_$e view $W dC_ 700; ONLY=${k}_$e LODCAM=${k}_$e view $X dD_ 700; done
done
for q in "dA_ dB_ draw_sheet.jpg" "dC_ dD_ draw_sheet_lod.jpg"; do set -- $q; $P -X utf8 $V/picdiff.py $V/$1 $V/$2 $V/$3 < /dev/null 2>&1 | tee -a $V/draw.log; done
[ "$(ls $V/d[AB]_*.png | wc -l)" = 48 ] && [ "$(ls $V/d[CD]_*.png | wc -l)" = 36 ] || BAD="$BAD; pictures missing"
say "END pictures$BAD"; echo "$([ "$BAD" ] && echo CHECK || echo OK)$BAD $(date '+%F %T')" > $V/draw.done
