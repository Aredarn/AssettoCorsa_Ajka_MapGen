#!/bin/bash
# v102: Veszprem only (the user: "CSAK a veszpremi resz legyen lebuildeve"). ajka, ajka_ext, bakony2, papa: the finished v101 kn5s as they are.
#   chain.sh check | chain.sh a | chain.sh b
#   a: build veszprem -> merge -> its border patches -> finish (holefill only where veszprem has roads) -> far ground off the roads -> slits -> road check with triangle
#      lists. Ends with marker chain_a.done: somebody looks at check_onroad_veszprem.txt and writes offroad_spots.json (may be {})
#   b: takes the spots off -> road check -> collision ground (far_groundskin.kn5, all regions) -> shared textures -> joined meshes -> checks -> pictures; marker chain_b.done
# Output out_merged/ajka_bakony_v102 (single meshes) and ajka_bakony_v102_draw (to install). NOTHING goes into the game; ajka_bakony_v101* is only read (hard links of the game).
# Every step under the memory guard; none while a game runs. A finished step is not done again.
R=G:/SteamLibrary/steamapps/common/Blender/bakony_ac; cd $R || exit 1
V=bridges/v102; O=bridges/v101; P=../5.3/python/bin/python.exe; LOG=$V/chain.log
V1=out_merged/ajka_bakony_v101; X1=out_merged/ajka_bakony_v101_draw; W=out_merged/ajka_bakony_v102; X=out_merged/ajka_bakony_v102_draw; K=veszprem_region_scenery.kn5
OTH="ajka_devecser_scenery.kn5 ajka_ext_scenery.kn5 bakony_region_scenery.kn5 papa_region_scenery.kn5"
say() { echo "$(date '+%F %T') $*" | tee -a $LOG; }
M=$V/chain_$1.done
stop() { say "STOPPED: $*"; [ "$1" = check ] || echo "STOPPED: $* $(date '+%F %T')" > $M; exit 1; }
. $O/wait_game.sh
CHK() { chk "$@"; }
for f in build_track.py detail_build.py streets.py roadnet.py mainroads.py signplan.py dual.py city.py junctions.py touge.py fuel_sites.py $V/groundskin.py $V/holefill_r.py $O/onroad_t.py $O/offroad.py $O/farcut.py $O/drawmerge.py; do $P -c "import ast,sys; ast.parse(open('$f',encoding='utf-8').read())" < /dev/null || { say "$f does not parse"; exit 1; }; done
for k in $OTH $K; do [ -f $V1/$k ] && [ -f $X1/$k ] || { say "$k is missing in v101"; exit 1; }; done
[ $(df -BG --output=avail . | tail -1 | tr -dc 0-9) -gt 40 ] || { say "less than 40 GB free"; exit 1; }
[ "$1" = check ] && { say "OK, could start"; exit 0; }
rm -f $M
md_other() { for k in $OTH; do [ $1/$k -ef $2/$k ] || stop "$1/$k is not v101's file any more"; done; }
if [ "$1" = a ]; then
  if [ ! -f $V/ok_build ]; then
    if [ -d out_veszprem ]; then if [ ! -e out_veszprem_v101 ]; then mv out_veszprem out_veszprem_v101; else mv out_veszprem out_veszprem_broken_$(date +%H%M%S); fi || stop "out_veszprem could not be moved"; fi
    [ -f $V/terrain_footprint_v101.npz ] || cp cache_veszprem/terrain_footprint.npz $V/terrain_footprint_v101.npz
    game 7000; say "veszprem build"; bash v100_build.sh veszprem > $V/build.txt 2>&1; grep -q '^OK' cache_v100/build_veszprem.done || stop "build: $(cat cache_v100/build_veszprem.done)"
    grep -c "skipped:\|failed:" cache_v100/build_veszprem/build.log; say "veszprem ok: $(stat -c %s out_veszprem/ac_track/$K) bytes (v101 $(stat -c %s out_veszprem_v101/ac_track/$K))"; date > $V/ok_build
  fi
  if [ ! -f $V/ok_merge ]; then
    [ -e $W ] && { mv $W ${W}_broken_$(date +%H%M%S) || stop "$W could not be moved"; }
    say "merge"; CHK merge 4000 $P -I merge_regions.py ajka_bakony_v102 out_ajka/ac_track out_bakony2/ac_track out_ajka_ext/ac_track out_papa/ac_track out_veszprem/ac_track > $V/merge.log 2>&1; grep -q "^merged 5" $V/merge.log || stop "merge, see $V/merge.log"
    for k in $OTH; do ln $V1/$k $W/_l.tmp && mv -f $W/_l.tmp $W/$k || stop "link $k"; done; md_other $W $V1
    A="$W/ajka_devecser_scenery.kn5 $W/ajka_ext_scenery.kn5 $W/bakony_region_scenery.kn5 $W/papa_region_scenery.kn5"
    for n in 1 2; do
      say "void under the horizon, pass $n"; CHK rim 6500 $P bridges/v99/rim.py $V/rim_$n.npz $A $W/$K >> $V/patch.txt 2>&1 || stop "rim $n, see $V/patch.txt"
      CHK rimpatch 6500 $P bridges/v99/rimpatch.py $W/_rim.tmp $W/$K $V/rim_$n.npz $A $W/$K >> $V/patch.txt 2>&1; [ ! -f $W/_rim.tmp ] || mv -f $W/_rim.tmp $W/$K      # (into veszprem's own kn5, v101 used papa's)
    done
    say "holes at veszprem's borders"; CHK patch 6500 $P -X utf8 $V/addpatch_lm.py $W/_patch.tmp $W/$K $A > $V/patch_lm.txt 2>&1 || stop "addpatch_lm, see $V/patch_lm.txt"; [ ! -f $W/_patch.tmp ] || mv -f $W/_patch.tmp $W/$K
    say "$(tail -4 $V/patch_lm.txt | tr '\n' ' ' | cut -c1-300)"; md_other $W $V1; date > $V/ok_merge
  fi
  if [ ! -f $V/ok_finish ]; then
    take() { [ -f $W/_s/$K ] && mv -f $W/_s/$K $W/$K; rm -f $W/_s/*.kn5 $W/_s/holefill.json; rmdir $W/_s; }      # (only veszprem's: the others had theirs in v101)
    mkdir -p $W/_s; say "lines painted twice"; CHK lines 6000 $P seam_paint.py $W $W/_s > $V/finish.txt 2>&1 || stop "seam_paint, see $V/finish.txt"; take
    mkdir -p $W/_s; say "small holes beside the roads"; CHK holes 6500 $P $V/holefill_r.py $W $W/_s veszprem_region >> $V/finish.txt 2>&1 || stop "holefill, see $V/finish.txt"; take
    md_other $W $V1; date > $V/ok_finish
  fi
  if [ ! -f $V/ok_farcut ]; then
    mkdir -p $W/_far; say "far ground off the roads"; CHK farcut 6500 $P -X utf8 $O/farcut.py $W/_far $W > $V/farcut.txt 2>&1 || stop "farcut, see $V/farcut.txt"
    [ -f $W/_far/$K ] && mv -f $W/_far/$K $W/$K; rm -f $W/_far/*.kn5; rmdir $W/_far; md_other $W $V1; say "$(grep 'far triangles cut' $V/farcut.txt | tr '\n' ' ')"; date > $V/ok_farcut
  fi
  if [ ! -f $V/ok_lines ]; then
    say "start places, rain, AI lines"; CHK spots 3000 $P -W ignore spots.py on $W >> $V/finish.txt 2>&1 || stop "spots"; $P rainfx.py on $W < /dev/null >> $V/finish.txt 2>&1; $P teleport.py off $W < /dev/null >> $V/finish.txt 2>&1
    CHK snap 5000 $P snap_lines.py $W $W >> $V/finish.txt 2>&1 || stop "snap_lines, see $V/finish.txt"; CHK snapcheck 5000 $P snap_lines.py $W --check > $V/snapcheck.txt 2>&1; say "$(grep '^ai ' $V/snapcheck.txt | cut -c1-160)"; date > $V/ok_lines
  fi
  if [ ! -f $V/ok_far ]; then
    mkdir -p $V/far; say "slits between the regions"; CHK seamfill 6500 $P -X utf8 $O/seamfill.py $W $V/far/far_seamfill.kn5 > $V/far/seamfill.txt 2>&1 || stop "seamfill, see $V/far/seamfill.txt"; [ -s $V/far/far_seamfill.kn5 ] || stop "far_seamfill.kn5"; date > $V/ok_far
  fi
  say "road check"; CHK onroad_v 5000 $P -X utf8 $O/onroad_t.py $V/check_onroad_veszprem.txt --tri $V/tri_veszprem.npz --ref out_veszprem/onroad_ref.npz $W/$K > $V/check_onroad_veszprem.log 2>&1; say "$(grep '^ON ROAD' $V/check_onroad_veszprem.log || echo 'did not run')"
  say "part a done"; echo "OK $(date '+%F %T')" > $M; exit 0
fi
[ "$1" = b ] || { echo "check, a or b"; exit 1; }
[ -f $V/ok_far ] || stop "part a is not done"; [ -f $V/offroad_spots.json ] || stop "$V/offroad_spots.json is missing"
if [ ! -f $V/ok_off ]; then
  if grep -q '"veszprem"' $V/offroad_spots.json; then
    CHK offroad 5000 $P -X utf8 $O/offroad.py $W/_off.tmp $W/$K $V/tri_veszprem.npz $V/offroad_spots.json veszprem > $V/offroad.txt 2>&1 && [ -s $W/_off.tmp ] || stop "offroad, see $V/offroad.txt"; mv -f $W/_off.tmp $W/$K; say "$(grep 'off the road' $V/offroad.txt)"
    cp $V/check_onroad_veszprem.txt $V/check_onroad_before.txt; CHK onroad_v 5000 $P -X utf8 $O/onroad.py $V/check_onroad_veszprem.txt --ref out_veszprem/onroad_ref.npz $W/$K > $V/check_onroad_veszprem.log 2>&1; say "after: $(grep '^ON ROAD' $V/check_onroad_veszprem.log)"
  fi; date > $V/ok_off
fi
if [ ! -f $V/ok_skin ]; then
  say "collision ground"; CHK groundskin 6500 $P -X utf8 $V/groundskin.py $W $V/far/far_groundskin.kn5 > $V/far/groundskin.txt 2>&1 || stop "groundskin, see $V/far/groundskin.txt"; [ -s $V/far/far_groundskin.kn5 ] || stop "far_groundskin.kn5"; say "$(tail -1 $V/far/groundskin.txt)"
  $P -X utf8 $O/addon_kn5.py $W $V1/far_horizon.kn5 $V/far/far_seamfill.kn5 $V/far/far_groundskin.kn5 < /dev/null > $V/far/addon.txt 2>&1; grep -q "^added" $V/far/addon.txt || stop "addon, see $V/far/addon.txt"; say "$(cat $V/far/addon.txt)"; date > $V/ok_skin
fi
if [ ! -f $V/ok_share ]; then CHK kn5share 5000 $P -X utf8 $O/kn5share.py $W > $V/share.txt 2>&1 || stop "kn5share, see $V/share.txt"; grep -q "MB -> " $V/share.txt || stop "kn5share"; md_other $W $V1; say "$(grep 'MB -> ' $V/share.txt | tail -1)"; date > $V/ok_share; fi
if [ ! -f $V/ok_draw ]; then
  [ -e $X ] && { mv $X ${X}_broken_$(date +%H%M%S) || stop "$X could not be moved"; }
  cp -rl $W $X || stop "copy"; for k in $OTH; do ln $X1/$k $X/_l.tmp && mv -f $X/_l.tmp $X/$k || stop "link $k"; done; md_other $X $X1
  CHK draw 6000 $P -X utf8 $O/drawmerge.py $X/$K $W/$K > $V/draw_one.txt 2>&1 || stop "drawmerge, see $V/draw_one.txt"; say "$(grep 'drawn meshes' $V/draw_one.txt)"; [ $X/$K -ef $W/$K ] && stop "$K is still the old file"
  $P -X utf8 $O/extdedupe.py $W/extension/ext_config.ini $X/extension/ext_config.new < /dev/null > $V/draw_ext.txt 2>&1 && mv -f $X/extension/ext_config.new $X/extension/ext_config.ini || stop "ext_config"; rm -f $X/kn5share.json; say "$(cat $V/draw_ext.txt)"; date > $V/ok_draw
fi
say "checks"; A=$(ls $X/*scenery.kn5)
CHK seams 6500 $P -W ignore -X utf8 bridges/v99/seams_near.py $V/seams.json $A > $V/check_seams.txt 2>&1; say "seams rc $?"
CHK spots 4000 $P -W ignore -X utf8 spots.py check $X > $V/check_spots.txt 2>&1; say "spots rc $? $(grep -c ': OK' $V/check_spots.txt) OK"
CHK snap 5000 $P -X utf8 snap_lines.py $X --check > $V/check_snap.txt 2>&1; say "$(grep '^ai ' $V/check_snap.txt | cut -c1-160)"
CHK steep 5000 $P -X utf8 -W ignore $V/steep.py $W/$K all $V1/$K > $V/check_steep.txt 2>&1; say "sudden drops: $(head -1 $V/check_steep.txt)"
for q in $V1 $W; do CHK signcheck 5000 $P -X utf8 $V/signcheck.py $q/$K > $V/check_signs_$(basename $q).txt 2>&1; say "signs: $(head -1 $V/check_signs_$(basename $q).txt | cut -c1-220)"; done
CHK ovl 5000 $P -X utf8 $O/ovl.py $W/$K $V/check_ovl.txt > $V/check_ovl.log 2>&1; say "ovl: $(grep -E 'post_in_house|house_in_house|post_on_road' $V/check_ovl.log | tr '\n' ' ')"
CHK onroad_x 5000 $P -X utf8 $O/onroad.py $V/check_onroad_draw.txt --ref out_veszprem/onroad_ref.npz $X/$K > $V/check_onroad_draw.log 2>&1; say "joined against single: $($P -X utf8 $O/drawcmp.py $V/check_onroad_veszprem.txt $V/check_onroad_draw.txt < /dev/null | head -1)"
game; $P -X utf8 $O/cpuload.py $X1 < /dev/null > $V/cpuload_v101.txt 2>&1; $P -X utf8 $O/cpuload.py $X < /dev/null > $V/cpuload_v102.txt 2>&1; grep "in draw range" $V/cpuload_v101.txt $V/cpuload_v102.txt | sed 's#.*/##' | tee -a $LOG
$P -X utf8 $O/whole.py $X < /dev/null | tail -9 | tee -a $LOG; md_other $X $X1
say "OK: $X (single meshes: $W), not installed"; echo "OK $(date '+%F %T')" > $M
