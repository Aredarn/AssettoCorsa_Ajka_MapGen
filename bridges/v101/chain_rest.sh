#!/bin/bash
# chain_rest.sh: what chain.sh had left when the PC restarted (2026-12-22 09:02): things off the lanes (offroad.py, offroad_spots.json), the road check once more, shared textures.
# Every step under the memory guard, none while a game runs. marker chain.done (OK / STOPPED), log chain.log; drawstep.sh goes on from there.
cd G:/SteamLibrary/steamapps/common/Blender/bakony_ac || exit 1; V=bridges/v101; P=../5.3/python/bin/python.exe; W=out_merged/ajka_bakony_v101; rm -f $V/chain.done
. $V/wait_game.sh
say() { echo "$(date '+%F %T') $*" | tee -a $V/chain.log; }
stop() { say "STOPPED: $*"; echo "STOPPED: $* $(date '+%F %T')" > $V/chain.done; exit 1; }
declare -A N=([ajka]=ajka_devecser [ajka_ext]=ajka_ext [bakony2]=bakony_region [papa]=papa_region [veszprem]=veszprem_region)
if [ ! -f $V/ok_off ]; then
  mkdir -p out_merged/v101_before_off; for r in ajka ajka_ext bakony2 papa veszprem; do k=${N[$r]}_scenery.kn5; [ -f out_merged/v101_before_off/$k ] || ln $W/$k out_merged/v101_before_off/$k || stop "copy of $k"; done      # (the files as built)
  for r in ajka bakony2 papa veszprem; do
    [ -f $V/ok_off_$r ] && continue; k=$W/${N[$r]}_scenery.kn5
    chk offroad 5000 $P -X utf8 $V/offroad.py $W/_off.tmp $k $V/tri_$r.npz $V/offroad_spots.json $r > $V/offroad_$r.txt 2>&1 && [ -s $W/_off.tmp ] || stop "offroad $r, see $V/offroad_$r.txt"
    mv -f $W/_off.tmp $k || stop "offroad $r move"; say "$(grep 'off the road' $V/offroad_$r.txt)"; date > $V/ok_off_$r
  done
  mkdir -p $W/_far; chk farcut 6500 $P -X utf8 $V/farcut.py $W/_far $W > $V/farcut.txt 2>&1 || stop "farcut, see $V/farcut.txt"
  for f in $W/_far/*scenery.kn5; do [ -e $f ] && { mv -f $f $W/$(basename $f) || stop "farcut move"; }; done; rmdir $W/_far; say "$(grep 'far triangles cut' $V/farcut.txt | tr '\n' ' ')"; date > $V/ok_off
fi
for r in ajka_ext veszprem papa bakony2 ajka; do
  [ -f $V/ok_on2_$r ] && continue; [ -f $V/check_onroad_${r}_before.txt ] || cp $V/check_onroad_$r.txt $V/check_onroad_${r}_before.txt; ref=""; [ -f out_$r/onroad_ref.npz ] && ref="--ref out_$r/onroad_ref.npz"
  chk onroad_$r 5000 $P -X utf8 $V/onroad.py $V/check_onroad_$r.txt $ref $W/${N[$r]}_scenery.kn5 > $V/check_onroad_$r.log 2>&1
  grep -q '^ON ROAD' $V/check_onroad_$r.log || stop "onroad $r did not run"; say "check onroad $r after: $(grep '^ON ROAD' $V/check_onroad_$r.log) $(grep '  ground:' $V/check_onroad_$r.log | sed 's/.*ground:/ground:/')"; date > $V/ok_on2_$r
done
if [ ! -f $V/ok_share ]; then
  chk kn5share 5000 $P -X utf8 $V/kn5share.py $W > $V/share.txt 2>&1 || stop "kn5share, see $V/share.txt"
  grep -q "MB -> " $V/share.txt || stop "kn5share, see $V/share.txt"
  chk kn5stat 5000 $P -X utf8 $V/kn5stat.py $V/kn5stat_v101.json $(ls $W/*scenery.kn5 $W/far_*.kn5) > $V/kn5stat_v101.txt 2>&1
  say "$(grep 'MB -> ' $V/share.txt | tail -1)"; date > $V/ok_share
fi
say "OK: built in $W, not installed"; echo "OK $(date '+%F %T')" > $V/chain.done
