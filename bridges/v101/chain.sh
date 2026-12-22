#!/bin/bash
# v101, the whole build: ajka -> ajka_ext -> bakony2 -> papa -> veszprem -> merge -> patches -> finish -> far land -> checks -> shared textures.
# NOTHING goes into the game (the coordinator installs, after the user says yes).
#   bash bridges/v101/chain.sh check     only says whether it could start
#   bash bridges/v101/chain.sh           runs (start it detached); a finished step is not done again, so it can be started again after a stop
# marker bridges/v101/chain.done (first word OK or STOPPED), log bridges/v101/chain.log.
# Same order and checks as bridges/v100/chain.sh, plus the far land (v101 points 3-4): far_horizon.kn5 (the DEM to 15 km past the
# built ground, drawn only) and far_seamfill.kn5 (the slits between two regions' ground), listed in every models_*.ini by addon_kn5.py.
# The v100 outputs are hard links of the installed game: they are only moved aside (ac_track_v100, ajka_bakony_v100m), never written.
R=G:/SteamLibrary/steamapps/common/Blender/bakony_ac; cd $R || exit 1
V=bridges/v101; P=../5.3/python/bin/python.exe; S=out_merged/ajka_bakony; W=out_merged/ajka_bakony_v101; LOG=$V/chain.log
say() { echo "$(date '+%F %T') $*" | tee -a $LOG; }
stop() { say "STOPPED: $*"; [ "$CHECK" ] || echo "STOPPED: $* $(date '+%F %T')" > $V/chain.done; exit 1; }
[ "$1" = check ] && CHECK=1 && LOG=/dev/null
for c in data data_b2 data_v101; do [ -f cache_v100/$c.done ] || stop "cache_v100/$c.done is missing"; done
[ -e $W ] && stop "$W is there already"
for r in ajka ajka_ext bakony2 papa veszprem; do TRACK=$r $P -X utf8 -c "import trackcfg" || stop "trackcfg does not load $r"; done
for f in build_track.py detail_build.py town_extras.py city.py junctions.py dual.py plant_yard.py ajka_landmarks.py streets.py roadnet.py ac_package.py bridges_auto.py landuse_build.py roundabouts.py road_clear.py touge.py bridges/v101/onroad.py; do
  $P -c "import ast,sys; ast.parse(open('$f',encoding='utf-8').read())" || stop "$f does not parse"
done
[ $(df -BG --output=avail . | tail -1 | tr -dc 0-9) -gt 80 ] || stop "less than 80 GB free"
[ "$CHECK" ] && { say "OK, could start"; exit 0; }
rm -f $V/chain.done
game() { while tasklist //FI "IMAGENAME eq acs.exe" 2>/dev/null | grep -qi acs.exe; do sleep 60; done; }      # nothing starts while the game runs
for q in ajka:ajka_devecser_scenery.kn5 ajka_ext:ajka_ext_scenery.kn5 bakony2:bakony_region_scenery.kn5; do
  r=${q%%:*}; k=${q##*:}; O=out_$r
  [ -f $V/ok_$r ] && { say "$r: built before"; continue; }
  if [ -d $O/ac_track ]; then
    if [ ! -d $O/ac_track_v100 ]; then mv $O/ac_track $O/ac_track_v100; else mv $O/ac_track $O/ac_track_broken_$(date +%H%M%S); fi || stop "$O/ac_track could not be moved"
  fi
  game; say "$r start"; bash bridges/build.sh $r v101_$r
  n=$(stat -c %s $O/ac_track/$k 2>/dev/null || echo 0); o=$(stat -c %s $O/ac_track_v100/$k)
  [ "$(grep -c Traceback bridges/build_$r.log)" = 0 ] && [ $((n*10)) -gt $((o*8)) ] || stop "$r not good: size $n (v100 $o), see bridges/build_$r.log"
  say "$r ok: $n bytes (v100 $o)"; date > $V/ok_$r
done
for r in papa veszprem; do
  [ -f $V/ok_$r ] && { say "$r: built before"; continue; }
  if [ -d out_$r ] && [ ! -e out_${r}_v100 ]; then mv out_$r out_${r}_v100 || stop "out_$r could not be moved"; fi      # (v100_build.sh would call it _broken_)
  game; say "$r start"; bash v100_build.sh $r > $V/build_$r.txt 2>&1
  grep -q '^OK' cache_v100/build_$r.done || stop "$r: $(cat cache_v100/build_$r.done)"
  o=$(ls out_${r}_v100/ac_track/*scenery.kn5 2>/dev/null | head -1); n=$(ls out_$r/ac_track/*scenery.kn5 | head -1)
  say "$r ok: $(stat -c %s $n) bytes (v100 $( [ -n "$o" ] && stat -c %s $o))"; date > $V/ok_$r
done
if [ ! -f $V/ok_merge ]; then
  if [ -d $S ]; then if [ ! -d ${S}_v100m ]; then mv $S ${S}_v100m; else mv $S ${S}_broken_$(date +%H%M%S); fi || stop "$S could not be moved"; fi
  game; say "merge"; bash run_heavy.sh merge $P -I merge_regions.py ajka_bakony out_ajka/ac_track out_bakony2/ac_track out_ajka_ext/ac_track out_papa/ac_track out_veszprem/ac_track > $V/merge.log 2>&1
  grep -q "^merged 5" $V/merge.log || stop "merge, see $V/merge.log"
  a=$S/ajka_devecser_scenery.kn5; e=$S/ajka_ext_scenery.kn5; b=$S/bakony_region_scenery.kn5; p=$S/papa_region_scenery.kn5; v=$S/veszprem_region_scenery.kn5
  for f in $a $e $b $p $v; do [ -f $f ] || stop "$f is missing"; done
  patch() { o=$1; shift; game; bash run_heavy.sh patch $P bridges/v99/addpatch.py $S/_patch.tmp $o "$@" >> $V/patch.txt 2>&1; [ ! -f $S/_patch.tmp ] || mv -f $S/_patch.tmp $o; }      # new file, the region's own stays
  say "holes at the borders"; patch $e $a $p $v; patch $b $a $e; patch $p $a $e $b; patch $v $a $e $b
  for n in 1 2 3; do
    say "void under the horizon, pass $n"; game; bash run_heavy.sh rim $P bridges/v99/rim.py $V/rim_$n.npz $a $e $b $p $v >> $V/patch.txt 2>&1 || stop "rim $n, see $V/patch.txt"
    patch_rim=$S/_rim.tmp; bash run_heavy.sh rimpatch $P bridges/v99/rimpatch.py $patch_rim $p $V/rim_$n.npz $a $e $b $p $v >> $V/patch.txt 2>&1; [ ! -f $patch_rim ] || mv -f $patch_rim $p
  done
  date > $V/ok_merge
fi
if [ ! -f $V/ok_finish ]; then
  [ -e $W ] && stop "$W is there already (a stopped finish: move it aside first)"
  game; say "finish"; bash finish_v100.sh $S $W > $V/finish.txt 2>&1 || stop "finish, see $V/finish.txt"
  date > $V/ok_finish
fi
if [ ! -f $V/ok_far ]; then
  mkdir -p $V/far
  game; say "far land: coverage"; bash run_heavy.sh cover $P -X utf8 $V/cover.py $W $V/far/cov101 > $V/far/cover.txt 2>&1 || stop "cover, see $V/far/cover.txt"
  game; say "far land: horizon"; bash run_heavy.sh horizon $P -X utf8 $V/horizon.py $V/far/cov101.npz $V/far/far_horizon.kn5 15 > $V/far/horizon.txt 2>&1 || stop "horizon, see $V/far/horizon.txt"
  game; say "far land: seam fill"; bash run_heavy.sh seamfill $P -X utf8 $V/seamfill.py $W $V/far/far_seamfill.kn5 > $V/far/seamfill.txt 2>&1 || stop "seamfill, see $V/far/seamfill.txt"
  for f in far_horizon far_seamfill; do [ -s $V/far/$f.kn5 ] || stop "$V/far/$f.kn5 is missing"; done
  $P -X utf8 $V/addon_kn5.py $W $V/far/far_horizon.kn5 $V/far/far_seamfill.kn5 > $V/far/addon.txt 2>&1 || stop "addon, see $V/far/addon.txt"
  grep -q "^added" $V/far/addon.txt || stop "addon, see $V/far/addon.txt"
  say "$(cat $V/far/addon.txt)"; date > $V/ok_far
fi
say "checks"; K=$(ls $W/*scenery.kn5)
for c in "seams:bridges/v99/seams_near.py $V/seams.json $K" "grass:bridges/v98/grass.py $V/grass.json $K" "bare:bridges/v100/bare.py $W" "views:$V/views.py $W" "lamps:bridges/v100/lamps.py $W" "spots:spots.py check $W"; do
  game; bash run_heavy.sh ${c%%:*} $P -W ignore -X utf8 ${c#*:} > $V/check_${c%%:*}.txt 2>&1; say "check ${c%%:*} rc $?"
done
for r in ajka_devecser ajka_ext bakony_region papa_region veszprem_region; do      # v101 point 5/6: things in houses, posts on roads
  game; bash run_heavy.sh ovl_$r $P -X utf8 $V/ovl.py $W/${r}_scenery.kn5 $V/check_ovl_$r.txt > $V/check_ovl_$r.log 2>&1; say "check ovl $r: $(grep -E 'post_in_house|house_in_house|post_on_road' $V/check_ovl_$r.log | tr '\n' ' ')"
done
for q in ajka:ajka_devecser ajka_ext:ajka_ext bakony2:bakony_region papa:papa_region veszprem:veszprem_region; do      # kerbs, islands, pavements, poles, signs, barriers on or up to 4.5 m above a carriageway, decks included
  r=${q%%:*}; ref=""; [ -f out_$r/onroad_ref.npz ] && ref="--ref out_$r/onroad_ref.npz"
  game; bash run_heavy.sh onroad_$r $P -X utf8 $V/onroad.py $V/check_onroad_$r.txt $ref $W/${q##*:}_scenery.kn5 > $V/check_onroad_$r.log 2>&1; say "check onroad $r: $(grep '^ON ROAD' $V/check_onroad_$r.log || echo 'did not run, see the log')"
done
if [ ! -f $V/ok_share ]; then      # v101 point 9: one copy of each texture for the whole map (last: the checks above read each kn5's own)
  game; bash run_heavy.sh kn5share $P -X utf8 $V/kn5share.py $W > $V/share.txt 2>&1 || stop "kn5share, see $V/share.txt"
  grep -q "MB -> " $V/share.txt || stop "kn5share, see $V/share.txt"
  game; bash run_heavy.sh kn5stat $P -X utf8 $V/kn5stat.py $V/kn5stat_v101.json $(ls $W/*scenery.kn5 $W/far_*.kn5) > $V/kn5stat_v101.txt 2>&1
  say "$(tail -1 $V/share.txt)"; date > $V/ok_share
fi
say "OK: built in $W, not installed"; echo "OK $(date '+%F %T')" > $V/chain.done
