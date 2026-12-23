#!/bin/bash
# v103: all five regions built again (the user's points 1-5, bridges/v103/LISTA.md), Veszprem with the whole town.   chain.sh check | a | b
#   a: ajka -> ajka_ext -> bakony2 -> papa -> veszprem -> merge -> border patches -> finish -> far ground off the roads -> spots, rain, lines -> slits -> road check with
#      triangle lists; marker chain_a.done. Somebody looks at check_onroad_*.txt and writes offroad_spots.json
#   b: takes the spots off -> collision ground -> shared textures -> joined meshes -> ground in two versions (terrlod.py) -> checks; marker chain_b.done
# Output out_merged/ajka_bakony_v103 (single meshes) and ajka_bakony_v103_draw (to install). NOTHING goes into the game; v101*, v102* are only read (hard links of the game).
# No step starts while a game runs; a running Blender of this chain is frozen while one runs (bench/pause_for_game.ps1). A finished step is not done again.
R=G:/SteamLibrary/steamapps/common/Blender/bakony_ac; cd $R || exit 1
V=bridges/v103; V2=bridges/v102; O=bridges/v101; P=../5.3/python/bin/python.exe; LOG=$V/chain.log
OLD=out_merged/ajka_bakony_v102; W=out_merged/ajka_bakony_v103; X=out_merged/ajka_bakony_v103_draw
KN="ajka:ajka_devecser ajka_ext:ajka_ext bakony2:bakony_region papa:papa_region veszprem:veszprem_region"
say() { echo "$(date '+%F %T') $*" | tee -a $LOG; }
M=$V/chain_$1.done
stop() { say "STOPPED: $*"; [ "$MODE" = check ] || echo "STOPPED: $* $(date '+%F %T')" > $M; exit 1; }
MODE=$1; . $O/wait_game.sh
CHK() { chk "$@"; }
for f in build_track.py detail_build.py streets.py roadnet.py mainroads.py signplan.py dual.py city.py junctions.py touge.py fuel_sites.py wear.py bld.py rails.py road_heights.py paint_plan.py trackcfg.py bridges_auto.py town_extras.py $V/terrlod.py $V/drawmerge3.py $V2/addpatch_lm.py $V2/groundskin.py $O/onroad_t.py $O/offroad.py $O/farcut.py $O/drawmerge.py; do $P -c "import ast,sys; ast.parse(open('$f',encoding='utf-8').read())" < /dev/null || { say "$f does not parse"; exit 1; }; done
for r in ajka ajka_ext bakony2 papa veszprem; do TRACK=$r $P -X utf8 -W ignore -c "import trackcfg as T; assert T.T.get('main_roads') and T.T.get('sign_plan')" < /dev/null || stop "trackcfg: $r"; done
for f in road_dz rails paint dual dual_ring dual_clear; do [ -s cache_shared/$f.json ] || stop "cache_shared/$f.json is missing"; done
grep -q "11 of 11" cache_v100/data_v103.done 2>/dev/null || stop "Veszprem's data: $(cat cache_v100/data_v103.done 2>/dev/null)"
[ $(df -BG --output=avail . | tail -1 | tr -dc 0-9) -gt 60 ] || stop "less than 60 GB free"
[ "$MODE" = check ] && { say "OK, could start"; exit 0; }
rm -f $M
kn() { echo "${1##*:}_scenery.kn5"; }
all() { for q in $KN; do echo "$1/$(kn $q)"; done; }
if [ "$MODE" = a ]; then
  # freezes this chain's own Blender while a game runs
  ( while :; do if grep -qE " (build_v103_|papa_build|veszprem_build)" out_ajka/heavy.lock/info 2>/dev/null; then b=$(tasklist //FI "IMAGENAME eq blender.exe" //FO CSV //NH 2>/dev/null | awk -F'","' '/blender/{print $2; exit}'); [ -n "$b" ] && powershell -NoProfile -ExecutionPolicy Bypass -File bench/pause_for_game.ps1 $b < /dev/null; fi; sleep 20; done ) > /dev/null 2>&1 & PAUSE=$!
  trap 'kill $PAUSE 2>/dev/null' EXIT
  for q in ajka:ajka_devecser ajka_ext:ajka_ext bakony2:bakony_region; do
    r=${q%%:*}; k=$(kn $q); [ -f $V/ok_$r ] && continue
    if [ -d out_$r/ac_track ]; then if [ ! -d out_$r/ac_track_v102 ]; then mv out_$r/ac_track out_$r/ac_track_v102; else mv out_$r/ac_track out_$r/ac_track_broken_$(date +%H%M%S); fi || stop "out_$r/ac_track could not be moved"; fi
    game 7000; say "$r build"; bash bridges/build.sh $r v103_$r; cp bridges/build_$r.log $V/build_$r.log
    n=$(stat -c %s out_$r/ac_track/$k 2>/dev/null || echo 0); o=$(stat -c %s out_$r/ac_track_v102/$k)
    [ "$(grep -c Traceback $V/build_$r.log)" = 0 ] && [ $((n*10)) -gt $((o*7)) ] || stop "$r not good: size $n (before $o), see $V/build_$r.log"
    say "$r ok: $n bytes (before $o); $(grep -c 'skipped:\|failed:' $V/build_$r.log) lines with skipped / failed"; date > $V/ok_$r
  done
  for r in papa veszprem; do
    [ -f $V/ok_$r ] && continue
    if [ -d out_$r ] && [ ! -e out_${r}_v102 ]; then mv out_$r out_${r}_v102 || stop "out_$r could not be moved"; fi
    game 7000; say "$r build"; bash v100_build.sh $r > $V/build_$r.txt 2>&1; grep -q '^OK' cache_v100/build_$r.done || stop "$r: $(cat cache_v100/build_$r.done)"
    cp cache_v100/build_$r/build.log $V/build_$r.log; say "$r ok: $(stat -c %s out_$r/ac_track/*scenery.kn5) bytes (before $(stat -c %s out_${r}_v102/ac_track/*scenery.kn5)); $(grep -c 'skipped:\|failed:' $V/build_$r.log) lines with skipped / failed"; date > $V/ok_$r
  done
  kill $PAUSE 2>/dev/null
  set -- $(all $W); a=$1; e=$2; b=$3; p=$4; v=$5
  if [ ! -f $V/ok_rim ]; then
    rm -f $V/ok_pat_*
    [ -e $W ] && { mv $W ${W}_broken_$(date +%H%M%S) || stop "$W could not be moved"; }
    say "merge"; CHK merge 4000 $P -I merge_regions.py ajka_bakony_v103 out_ajka/ac_track out_bakony2/ac_track out_ajka_ext/ac_track out_papa/ac_track out_veszprem/ac_track > $V/merge.log 2>&1; grep -q "^merged 5" $V/merge.log || stop "merge, see $V/merge.log"
    # own files, whatever the merge linked
    for f in $(all $W); do [ "$(stat -c %h $f)" = 1 ] || { cp $f $W/_c.tmp && mv -f $W/_c.tmp $f || stop "copy $f"; }; done
    for n in 1 2 3; do
      say "void under the horizon, pass $n"; CHK rim 6500 $P bridges/v99/rim.py $V/rim_$n.npz $a $e $b $p $v > $V/patch_$n.txt 2>&1 || stop "rim $n, see $V/patch_$n.txt"
      CHK rimpatch 6500 $P bridges/v99/rimpatch.py $W/_rim.tmp $p $V/rim_$n.npz $a $e $b $p $v >> $V/patch_$n.txt 2>&1; [ ! -f $W/_rim.tmp ] || mv -f $W/_rim.tmp $p
    done
    date > $V/ok_rim
  fi
  if [ ! -f $V/ok_merge ]; then
    pat() { o=$1; shift; m=$V/ok_pat_$(basename $o .kn5); [ -f $m ] && return; CHK patch 7000 $P -X utf8 $V2/addpatch_lm.py $W/_patch.tmp $o "$@" >> $V/patch_lm.txt 2>&1 || stop "addpatch_lm $(basename $o), see $V/patch_lm.txt"; [ ! -f $W/_patch.tmp ] || mv -f $W/_patch.tmp $o; date > $m; }
    say "holes at the borders"; pat $e $a $p $v; pat $b $a $e; pat $p $a $e $b; pat $v $a $e $b
    say "$(grep 'patch over real ground' $V/patch_lm.txt | tr '\n' ' ' | cut -c1-300)"; date > $V/ok_merge
  fi
  if [ ! -f $V/ok_finish ]; then
    step() { for f in $W/_s/*.kn5; do [ -e "$f" ] && mv -f "$f" "$W/$(basename "$f")"; done; rm -f $W/_s/*.json; rmdir $W/_s; }
    mkdir -p $W/_s; say "lines painted twice"; CHK lines 6000 $P seam_paint.py $W $W/_s > $V/finish.txt 2>&1 || stop "seam_paint, see $V/finish.txt"; step
    mkdir -p $W/_s; say "small holes beside the roads"; CHK holes 6500 $P holefill.py $W $W/_s >> $V/finish.txt 2>&1 || stop "holefill, see $V/finish.txt"; step
    date > $V/ok_finish
  fi
  if [ ! -f $V/ok_farcut ]; then
    mkdir -p $W/_far; say "far ground off the roads"; CHK farcut 6500 $P -X utf8 $O/farcut.py $W/_far $W > $V/farcut.txt 2>&1 || stop "farcut, see $V/farcut.txt"
    for f in $W/_far/*.kn5; do [ -e "$f" ] && mv -f "$f" "$W/$(basename "$f")"; done; rmdir $W/_far; say "$(grep 'far triangles cut' $V/farcut.txt | tr '\n' ' ' | cut -c1-300)"; date > $V/ok_farcut
  fi
  if [ ! -f $V/ok_lines ]; then
    say "start places, rain, AI lines"; CHK spots 3000 $P -W ignore spots.py on $W >> $V/finish.txt 2>&1 || stop "spots"; $P rainfx.py on $W < /dev/null >> $V/finish.txt 2>&1; $P teleport.py off $W < /dev/null >> $V/finish.txt 2>&1
    CHK snap 5000 $P snap_lines.py $W $W >> $V/finish.txt 2>&1 || stop "snap_lines, see $V/finish.txt"; CHK snapcheck 5000 $P snap_lines.py $W --check > $V/snapcheck.txt 2>&1; say "$(grep '^ai ' $V/snapcheck.txt | cut -c1-160)"; date > $V/ok_lines
  fi
  if [ ! -f $V/ok_far ]; then
    mkdir -p $V/far; say "slits between the regions"; CHK seamfill 6500 $P -X utf8 $O/seamfill.py $W $V/far/far_seamfill.kn5 > $V/far/seamfill.txt 2>&1 || stop "seamfill, see $V/far/seamfill.txt"; [ -s $V/far/far_seamfill.kn5 ] || stop "far_seamfill.kn5"
say "land beyond the edge, new (Veszprem grew)"; CHK cover 6500 $P -X utf8 $O/cover.py $W $V/far/cov103 > $V/far/cover.txt 2>&1 || stop "cover, see $V/far/cover.txt"
    CHK horizon 6500 $P -X utf8 $O/horizon.py $V/far/cov103.npz $V/far/far_horizon.kn5 15 > $V/far/horizon.txt 2>&1 || stop "horizon, see $V/far/horizon.txt"; [ -s $V/far/far_horizon.kn5 ] || stop "far_horizon.kn5"; date > $V/ok_far
  fi
  for q in $KN; do r=${q%%:*}; ref=""; [ -f out_$r/onroad_ref.npz ] && ref="--ref out_$r/onroad_ref.npz"; [ -f $V/ok_road_$r ] && continue
    CHK onroad_$r 5000 $P -X utf8 $O/onroad_t.py $V/check_onroad_$r.txt --tri $V/tri_$r.npz $ref $W/$(kn $q) > $V/check_onroad_$r.log 2>&1; say "$r $(grep '^ON ROAD' $V/check_onroad_$r.log || echo 'did not run')"; grep -q '^ON ROAD' $V/check_onroad_$r.log && date > $V/ok_road_$r; done
  say "part a done"; echo "OK $(date '+%F %T')" > $M; exit 0
fi
[ "$MODE" = b ] || { echo "check, a or b"; exit 1; }
[ -f $V/ok_far ] || stop "part a is not done"; [ -f $V/offroad_spots.json ] || stop "$V/offroad_spots.json is missing"
for q in $KN; do r=${q%%:*}; k=$(kn $q); [ -f $V/ok_off_$r ] && continue
  if grep -q "\"$r\"" $V/offroad_spots.json; then
    CHK offroad 5000 $P -X utf8 $O/offroad.py $W/_off.tmp $W/$k $V/tri_$r.npz $V/offroad_spots.json $r > $V/offroad_$r.txt 2>&1 && [ -s $W/_off.tmp ] || stop "offroad $r, see $V/offroad_$r.txt"; mv -f $W/_off.tmp $W/$k; say "$(grep 'off the road' $V/offroad_$r.txt)"
    ref=""; [ -f out_$r/onroad_ref.npz ] && ref="--ref out_$r/onroad_ref.npz"; cp $V/check_onroad_$r.txt $V/check_onroad_before_$r.txt; CHK onroad_$r 5000 $P -X utf8 $O/onroad.py $V/check_onroad_$r.txt $ref $W/$k > $V/check_onroad_$r.log 2>&1; say "after: $r $(grep '^ON ROAD' $V/check_onroad_$r.log)"
  fi; date > $V/ok_off_$r
done
if [ ! -f $V/ok_skin ]; then
  say "collision ground"; CHK groundskin 6500 $P -X utf8 $V2/groundskin.py $W $V/far/far_groundskin.kn5 > $V/far/groundskin.txt 2>&1 || stop "groundskin, see $V/far/groundskin.txt"; [ -s $V/far/far_groundskin.kn5 ] || stop "far_groundskin.kn5"; say "$(tail -1 $V/far/groundskin.txt)"
  $P -X utf8 $O/addon_kn5.py $W $V/far/far_horizon.kn5 $V/far/far_seamfill.kn5 $V/far/far_groundskin.kn5 < /dev/null > $V/far/addon.txt 2>&1; grep -q "^added" $V/far/addon.txt || stop "addon, see $V/far/addon.txt"; say "$(cat $V/far/addon.txt)"; date > $V/ok_skin
fi
if [ ! -f $V/ok_share ]; then CHK kn5share 5000 $P -X utf8 $O/kn5share.py $W > $V/share.txt 2>&1 || stop "kn5share, see $V/share.txt"; grep -q "MB -> " $V/share.txt || stop "kn5share"; say "$(grep 'MB -> ' $V/share.txt | tail -1)"; date > $V/ok_share; fi
if [ ! -f $V/ok_draw ]; then
  [ -e $X ] && { mv $X ${X}_broken_$(date +%H%M%S) || stop "$X could not be moved"; }
  cp -rl $W $X || stop "copy"; rm -f $V/terrlod.jsonl
  for q in $KN; do k=$(kn $q)
    CHK draw 6000 $P -X utf8 $V/drawmerge3.py $X/_d.tmp $W/$k > $V/draw_one.txt 2>&1 || stop "drawmerge $k, see $V/draw_one.txt"; say "$(grep 'drawn meshes' $V/draw_one.txt)"
    for t in 1 2 3; do CHK terrlod 6000 $P -X utf8 $V/terrlod.py cut $X/_t.tmp $X/_d.tmp $V/far/land_${k%%_scenery*}.npz $V/terrlod.jsonl > $V/terr_one.txt 2>&1 && break; [ $t = 3 ] && stop "terrlod $k, see $V/terr_one.txt"; done; say "$(grep 'two versions' $V/terr_one.txt)"      # (once its own check found a bad file, the second time it was good)
    mv -f $X/_t.tmp $X/$k && rm -f $X/_d.tmp; [ $X/$k -ef $W/$k ] && stop "$k is still the old file"
  done
  CHK farland 6000 $P -X utf8 -W ignore $V/terrlod.py far $V/far/far_ground.kn5 $V/far/land_*.npz > $V/far/ground.txt 2>&1 || stop "far ground, see $V/far/ground.txt"; say "$(tail -1 $V/far/ground.txt | cut -c1-200)"
  $P -X utf8 $O/addon_kn5.py $X $V/far/far_ground.kn5 $V/far/far_horizon.kn5 $V/far/far_seamfill.kn5 $V/far/far_groundskin.kn5 < /dev/null > $V/far/addon2.txt 2>&1; grep -q "^added" $V/far/addon2.txt || stop "addon, see $V/far/addon2.txt"; say "$(cat $V/far/addon2.txt)"
  $P -X utf8 $O/extdedupe.py $W/extension/ext_config.ini $X/extension/ext_config.new < /dev/null > $V/draw_ext.txt 2>&1 && mv -f $X/extension/ext_config.new $X/extension/ext_config.ini || stop "ext_config"; rm -f $X/kn5share.json; say "$(cat $V/draw_ext.txt)"; date > $V/ok_draw
fi
say "checks"
CHK seams 6500 $P -W ignore -X utf8 bridges/v99/seams_near.py $V/seams.json $(all $W) > $V/check_seams.txt 2>&1; say "seams rc $?"
CHK spots 4000 $P -W ignore -X utf8 spots.py check $X > $V/check_spots.txt 2>&1; say "spots rc $? $(grep -c ': OK' $V/check_spots.txt) OK"
CHK snap 5000 $P -X utf8 snap_lines.py $X --check > $V/check_snap.txt 2>&1; say "$(grep '^ai ' $V/check_snap.txt | cut -c1-160)"
for q in $KN; do k=$(kn $q); r=${q%%:*}
  for d in $OLD $W; do CHK signcheck 5000 $P -X utf8 $V2/signcheck.py $d/$k > $V/check_signs_$(basename $d)_$r.txt 2>&1; say "signs $r: $(grep 'posts with' $V/check_signs_$(basename $d)_$r.txt | cut -c1-220)"; done
  CHK ovl 5000 $P -X utf8 $O/ovl.py $W/$k $V/check_ovl_$r.txt > $V/check_ovl_$r.log 2>&1; say "ovl $r: $(grep -E 'post_in_house|house_in_house|post_on_road' $V/check_ovl_$r.log | tr '\n' ' ')"
done
for q in $KN; do k=$(kn $q); r=${q%%:*}; CHK side 5000 $P -X utf8 -W ignore $V/side.py $r $W/$k $OLD/$k "-60000,-60000,90000,90000" > $V/check_side_$r.txt 2>&1; say "side streets at raised roads, $r: $(grep -c steepest $V/check_side_$r.txt) steeper than 12 %, $(head -2 $V/check_side_$r.txt | tail -1 | cut -c1-120)"; done
CHK built 5000 $P -X utf8 -W ignore $V/built.py $V/built_new.npz $(all $W) > $V/check_built.txt 2>&1; for f in built built_new; do say "straights: $($P -X utf8 -W ignore $V/bcount.py $V/$f.npz < /dev/null | head -1)"; done
game; $P -X utf8 $O/cpuload.py $OLD""_draw < /dev/null > $V/cpuload_v102.txt 2>&1; $P -X utf8 $O/cpuload.py $X < /dev/null > $V/cpuload_v103.txt 2>&1; grep "in draw range" $V/cpuload_v102.txt $V/cpuload_v103.txt | sed 's#.*/##' | tee -a $LOG
$P -X utf8 $O/whole.py $X < /dev/null | tail -9 | tee -a $LOG
say "OK: $X (single meshes: $W), not installed"; echo "OK $(date '+%F %T')" > $M
