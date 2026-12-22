#!/bin/bash
# onrest.sh [regions...]: the road check with its triangle lists (for offroad.py), each region under the memory guard, never while a game runs
cd G:/SteamLibrary/steamapps/common/Blender/bakony_ac || exit 1; V=bridges/v101; P=../5.3/python/bin/python.exe; W=out_merged/ajka_bakony_v101; rm -f $V/onrest.done
. $V/wait_game.sh
say() { echo "$(date '+%F %T') $*" | tee -a $V/chain.log; }
declare -A N=([ajka]=ajka_devecser [ajka_ext]=ajka_ext [bakony2]=bakony_region [papa]=papa_region [veszprem]=veszprem_region)
if [ "$1" = test ]; then
  chk onroad_t 5000 $P -X utf8 $V/onroad_t.py $V/onroad_aj104_t.txt --tri $V/tri_aj104.npz --ref out_boxtest/aj104/onroad_ref.npz out_boxtest/aj104/ac_track/ajka_devecser_scenery.kn5 > $V/onroad_aj104_t.log 2>&1
  $P -X utf8 $V/drawcmp.py $V/onroad_aj104.txt $V/onroad_aj104_t.txt < /dev/null || { say "onroad_t differs from onroad"; date > $V/onrest.done; exit 1; }
  shift
fi
for r in ${*:-veszprem papa bakony2 ajka_ext ajka}; do
  ref=""; [ -f out_$r/onroad_ref.npz ] && ref="--ref out_$r/onroad_ref.npz"
  chk onroad_$r 5000 $P -X utf8 $V/onroad_t.py $V/check_onroad_$r.txt --tri $V/tri_$r.npz $ref $W/${N[$r]}_scenery.kn5 > $V/check_onroad_$r.log 2>&1
  say "check onroad $r: $(grep '^ON ROAD' $V/check_onroad_$r.log || echo "did not run ($(tail -1 $V/check_onroad_$r.log))")"
done
date > $V/onrest.done
