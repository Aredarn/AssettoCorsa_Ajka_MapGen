#!/bin/bash
# drawstep.sh: v101 point 11 (processor load), part of v101 ("ezzel shipeld a v101-et"). Waits for chain.sh's chain.done to say OK. Reads out_merged/ajka_bakony_v101
# only; the result is a second folder, out_merged/ajka_bakony_v101_draw: joined drawn meshes, one copy of the grass / lamp settings; then the usual checks on it,
# held against the same checks on the version without this step. Nothing goes into the game.
# marker bridges/v101/draw.done (OK / CHECK = something differs / STOPPED), log bridges/v101/draw.log
R=G:/SteamLibrary/steamapps/common/Blender/bakony_ac; cd $R || exit 1
V=bridges/v101; P=../5.3/python/bin/python.exe; W=out_merged/ajka_bakony_v101; X=out_merged/ajka_bakony_v101_draw; C=$V/draw_check; BAD=""
say() { echo "$(date '+%F %T') $*" | tee -a $V/draw.log; }
stop() { say "STOPPED: $*"; echo "STOPPED: $* $(date '+%F %T')" > $V/draw.done; exit 1; }
odd() { say "DIFFERS: $*"; BAD="$BAD; $*"; }
. $V/wait_game.sh                                   # (game, chk: no game running, room in the RAM, the memory guard; 2026-12-22)
heavy() { local l=$1; shift; chk $l 6000 "$@"; }
rm -f $V/draw.done; mkdir -p $C
until grep -q '^OK' $V/chain.done 2>/dev/null; do sleep 60; done
[ -d $W ] || stop "$W is missing"; [ -f $V/ok_share ] || stop "the shared-texture step is not done"
if [ ! -f $V/ok_draw ]; then
  [ -e $X ] && stop "$X is there already (half made: move it aside first)"
  [ $(df -BG --output=avail . | tail -1 | tr -dc 0-9) -gt 20 ] || stop "less than 20 GB free"
  say "start"; cp -rl $W $X || stop "copy"
  rm -f $V/draw_rep.jsonl
  for f in $W/*scenery.kn5; do
    b=$(basename $f); heavy draw $P -X utf8 $V/drawmerge.py $X/$b $f $V/draw_rep.jsonl > $V/draw_one.txt 2>&1 || { cat $V/draw_one.txt >> $V/draw.log; stop "$b"; }      # (a new file takes the link's place)
    say "$(grep 'drawn meshes' $V/draw_one.txt)"
    [ "$f" -ef "$X/$b" ] && stop "$b is still the old file"
  done
  $P -X utf8 $V/extdedupe.py $W/extension/ext_config.ini $X/extension/ext_config.new < /dev/null > $V/draw_ext.txt 2>&1 && mv -f $X/extension/ext_config.new $X/extension/ext_config.ini || stop "ext_config"
  say "$(cat $V/draw_ext.txt)"; date > $V/ok_draw
fi
game; $P -X utf8 $V/cpuload.py $W < /dev/null > $V/cpuload_before.txt 2>&1; game; $P -X utf8 $V/cpuload.py $X < /dev/null > $V/cpuload_after.txt 2>&1
say "before:"; grep "ALL\|in draw range" $V/cpuload_before.txt | tee -a $V/draw.log; say "after:"; grep "ALL\|in draw range" $V/cpuload_after.txt | tee -a $V/draw.log
# the usual checks, on both
for q in ajka:ajka_devecser ajka_ext:ajka_ext bakony2:bakony_region papa:papa_region veszprem:veszprem_region; do
  r=${q%%:*}; ref=""; [ -f out_$r/onroad_ref.npz ] && ref="--ref out_$r/onroad_ref.npz"
  heavy onroad_$r $P -X utf8 $V/onroad.py $C/onroad_$r.txt $ref $X/${q##*:}_scenery.kn5 > $C/onroad_$r.log 2>&1
  say "onroad $r: $(grep '^ON ROAD' $C/onroad_$r.log || echo 'did not run')"
  grep -q '^ON ROAD' $C/onroad_$r.log || odd "onroad $r did not run"; t=$($P -X utf8 $V/drawcmp.py $V/check_onroad_$r.txt $C/onroad_$r.txt < /dev/null 2>&1) || odd "onroad $r"; say "  $t"
done
heavy seams $P -W ignore -X utf8 bridges/v99/seams_near.py $C/seams.json $X/*scenery.kn5 > $C/seams.txt 2>&1
[ -s $C/seams.json ] && cmp -s <($P -c "import json,sys; print(json.dumps(json.load(open(sys.argv[1])),sort_keys=True).replace('_v101_draw','_v101'))" $C/seams.json < /dev/null) <($P -c "import json,sys; print(json.dumps(json.load(open(sys.argv[1])),sort_keys=True))" $V/seams.json < /dev/null) && say "seams: the same" || odd "seams"
for d in $W $X; do t=$(basename $d); heavy spots $P -W ignore -X utf8 spots.py check $d 2>/dev/null | grep "^check" > $C/spots_$t.txt; heavy snap $P -X utf8 snap_lines.py $d --check 2>/dev/null | grep -v "heavy" > $C/snap_$t.txt; done
for t in spots snap; do [ -s $C/${t}_ajka_bakony_v101_draw.txt ] && cmp -s $C/${t}_ajka_bakony_v101.txt $C/${t}_ajka_bakony_v101_draw.txt && say "$t: the same: $(tail -1 $C/${t}_ajka_bakony_v101_draw.txt | cut -c1-160)" || odd "$t"; done
# pictures: every triangle there is, and (LODCAM) only what the game would draw from that camera
rm -f $V/draw_cams.json
for q in "$W dA_" "$X dB_"; do
  set -- $q; game; VIEWS=$R/$V/vsix.json CAMS=$R/$V/draw_cams.json DIR=$1 OUTP=$R/$V/$2 RAD=450 NOSHADOW=1 bash run_heavy.sh drawview $P $V/guarded.py --most 10000 --log $V/guard_checks.log -- ../blender.exe -b -t 6 --factory-startup -P $V/view2.py > $V/draw_view_$2.txt 2>&1
done
if [ -s $V/draw_cams.json ]; then
  for k in ajka papa vesz zirc dev8 kab; do for e in l d3 d8; do for q in "$W dC_" "$X dD_"; do
    set -- $q; game; ONLY=${k}_$e LODCAM=${k}_$e VIEWS=$R/$V/vsix.json CAMS=$R/$V/draw_cams.json DIR=$1 OUTP=$R/$V/$2 RAD=700 NOSHADOW=1 bash run_heavy.sh drawview $P $V/guarded.py --most 10000 --log $V/guard_checks.log -- ../blender.exe -b -t 6 --factory-startup -P $V/view2.py >> $V/draw_view_$2.txt 2>&1
  done; done; done
else odd "no pictures, see draw_view_dA_.txt"; fi
for q in "dA_ dB_ draw_sheet.jpg" "dC_ dD_ draw_sheet_lod.jpg"; do set -- $q; $P -X utf8 $V/picdiff.py $V/$1 $V/$2 $V/$3 < /dev/null 2>&1 | tee -a $V/draw.log; done
say "END: $X (without this step: $W)$BAD"; echo "$([ "$BAD" ] && echo CHECK || echo OK)$BAD $(date '+%F %T')" > $V/draw.done
