#!/bin/bash
# bakony2 and Veszprem built again (mainroads.py: photo heights counted twice at the loop, slip roads askew beside rings and main roads) and put among the three finished regions, which keep
# their border patches, small holes and cuts. Then chain.sh a goes on from the far ground. Finished steps (ok_re_*) are not done again.
R=G:/SteamLibrary/steamapps/common/Blender/bakony_ac; cd $R || exit 1
V=bridges/v103; V2=bridges/v102; O=bridges/v101; P=../5.3/python/bin/python.exe; LOG=$V/chain.log; W=out_merged/ajka_bakony_v103; N=out_merged/ajka_bakony_v103_new; KV=veszprem_region_scenery.kn5; KB=bakony_region_scenery.kn5
say() { echo "$(date '+%F %T') [again] $*" | tee -a $LOG; }; stop() { say "STOPPED: $*"; echo "STOPPED: $* $(date '+%F %T')" > $V/revesz.done; exit 1; }
. $O/wait_game.sh; CHK() { chk "$@"; }; rm -f $V/revesz.done
[ "$(ls $W/*_scenery.kn5 | wc -l)" = 5 ] && [ ! -e $W/_s ] && [ ! -e $W/_far ] || stop "$W is not whole"
for f in mainroads build_track detail_textures holefill; do $P -c "import ast; ast.parse(open('$f.py',encoding='utf-8').read())" < /dev/null || stop "$f.py does not parse"; done
[ $(df -BG --output=avail . | tail -1 | tr -dc 0-9) -gt 40 ] || stop "less than 40 GB free"
( while :; do if grep -qE " (build_v103_|papa_build|veszprem_build)" out_ajka/heavy.lock/info 2>/dev/null; then b=$(tasklist //FI "IMAGENAME eq blender.exe" //FO CSV //NH 2>/dev/null | awk -F'","' '/blender/{print $2; exit}'); [ -n "$b" ] && powershell -NoProfile -ExecutionPolicy Bypass -File bench/pause_for_game.ps1 $b < /dev/null; fi; sleep 20; done ) > /dev/null 2>&1 & PAUSE=$!
trap 'kill $PAUSE 2>/dev/null' EXIT
if [ ! -f $V/ok_re_bakony2 ]; then
  if [ -d out_bakony2/ac_track ]; then a=out_bakony2/ac_track_v103a; [ -e $a ] && a=out_bakony2/ac_track_broken_$(date +%H%M%S); mv out_bakony2/ac_track $a || stop "out_bakony2/ac_track could not be moved"; fi
  [ -f $V/build_bakony2_a.log ] || cp $V/build_bakony2.log $V/build_bakony2_a.log; game 7000; say "bakony2 build"; bash bridges/build.sh bakony2 v103_bakony2; cp bridges/build_bakony2.log $V/build_bakony2.log
  n=$(stat -c %s out_bakony2/ac_track/$KB 2>/dev/null || echo 0); o=$(stat -c %s out_bakony2/ac_track_v103a/$KB)
  [ "$(grep -c Traceback $V/build_bakony2.log)" = 0 ] && [ $((n*100)) -gt $((o*97)) ] || stop "bakony2 not good: size $n (before $o)"
  say "bakony2 ok: $n bytes (before $o); $(grep -c 'skipped:\|failed:' $V/build_bakony2.log) lines with skipped / failed"; date > $V/ok_re_bakony2
fi
if [ ! -f $V/ok_re_veszprem ]; then
  [ -e out_veszprem_v103a ] || { mv out_veszprem out_veszprem_v103a || stop "out_veszprem could not be moved"; }
  [ -f $V/build_veszprem_a.log ] || cp $V/build_veszprem.log $V/build_veszprem_a.log; game 7000; say "veszprem build"; bash v100_build.sh veszprem > $V/build_veszprem2.txt 2>&1; grep -q '^OK' cache_v100/build_veszprem.done || stop "$(cat cache_v100/build_veszprem.done)"
  cp cache_v100/build_veszprem/build.log $V/build_veszprem.log; n=$(stat -c %s out_veszprem/ac_track/$KV); o=$(stat -c %s out_veszprem_v103a/ac_track/$KV); [ $((n*100)) -gt $((o*97)) ] || stop "veszprem not good: size $n (before $o)"
  say "veszprem ok: $n bytes (before $o); $(grep -c 'skipped:\|failed:' $V/build_veszprem.log) lines with skipped / failed"; date > $V/ok_re_veszprem
fi
kill $PAUSE 2>/dev/null
if [ ! -f $V/ok_re_merge ]; then
  [ -e $N ] && { mv $N ${N}_broken_$(date +%H%M%S) || stop "$N could not be moved"; }
  say "merge"; CHK merge 4000 $P -I merge_regions.py ajka_bakony_v103_new out_ajka/ac_track out_bakony2/ac_track out_ajka_ext/ac_track out_papa/ac_track out_veszprem/ac_track > $V/merge2.log 2>&1; grep -q "^merged 5" $V/merge2.log || stop "merge, see $V/merge2.log"
  for k in $KV $KB; do cp $N/$k $N/_c.tmp && mv -f $N/_c.tmp $N/$k || stop "copy"; done
  for k in ajka_devecser ajka_ext papa_region; do rm -f $N/${k}_scenery.kn5; mv $W/${k}_scenery.kn5 $N/ || stop "$k could not be moved"; done
  mv $W ${W}_a && mv $N $W || stop "the folders could not be changed over"; date > $V/ok_re_merge
fi
a=$W/ajka_devecser_scenery.kn5; e=$W/ajka_ext_scenery.kn5; b=$W/$KB; v=$W/$KV
pat() { o=$1; shift; m=$V/ok_re_pat_$(basename $o .kn5); [ -f $m ] && return; CHK patch 7000 $P -X utf8 $V2/addpatch_lm.py $W/_patch.tmp $o "$@" >> $V/patch_lm2.txt 2>&1 || stop "addpatch_lm $(basename $o), see $V/patch_lm2.txt"; [ ! -f $W/_patch.tmp ] || mv -f $W/_patch.tmp $o; date > $m; }
say "holes at the borders"; pat $b $a $e; pat $v $a $e $b; say "$(grep 'patch over real ground' $V/patch_lm2.txt | tr '\n' ' ')"
step() { for f in $W/_s/*.kn5; do [ -e "$f" ] && mv -f "$f" "$W/$(basename "$f")"; done; rm -f $W/_s/*.json; rmdir $W/_s; }
if [ ! -f $V/ok_re_lines ]; then mkdir -p $W/_s; say "lines painted twice"; CHK lines 6000 $P seam_paint.py $W $W/_s > $V/finish2.txt 2>&1 || stop "seam_paint, see $V/finish2.txt"; step; date > $V/ok_re_lines; fi
if [ ! -f $V/ok_re_holes ]; then mkdir -p $W/_s; say "small holes beside the roads, two at a time"; CHK holes 6500 $P -X utf8 $V/holes2.py $W $W/_s >> $V/finish2.txt 2>&1 || stop "holefill, see $V/finish2.txt"; step; say "$(tail -4 $V/finish2.txt | grep 'rc 0' | cut -c1-160 | tr '\n' ' ')"; date > $V/ok_re_holes; fi
rm -f $V/ok_farcut $V/ok_lines $V/ok_far $V/ok_road_* $V/chain_a.done
say "done, the chain goes on"; echo "OK $(date '+%F %T')" > $V/revesz.done
exec bash $V/chain.sh a
