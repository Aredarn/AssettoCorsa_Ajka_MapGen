#!/usr/bin/env bash
# first pictures of papa, after papa_build.sh is done. marker cache_papa/shots.done
R=/g/SteamLibrary/steamapps/common/Blender/bakony_ac; cd $R || exit 1; W=$(cygpath -m $R); rm -f cache_papa/shots.done
until [ -f cache_papa/build.done ]; do sleep 30; done
grep -q "CHECKS DONE" cache_papa/build.done || { echo "no pictures: $(cat cache_papa/build.done)" > cache_papa/shots.done; exit 2; }
K=$(ls out_papa/ac_track/*scenery.kn5 | head -1); mkdir -p cache_papa/shots
# only what decides whether papa can be merged: both seams, one bridge, two stations; the other views later (ONLY= all)
ONLY=${ONLY-seamA_1,seamA_2,seamA_3,seamA_air,seamB_1,seamB_2,seamB_3,seamB_air,bridge4620,papa_oil_air,papa_shell_eye}; export ONLY
( cd .. && RAD=300 FILES="$W/out_ajka/ac_track/ajka_devecser_scenery.kn5;$W/out_ajka_ext/ac_track/ajka_ext_scenery.kn5;$W/$K" OUTP=$W/cache_papa/shots/ \
  bash bakony_ac/run_heavy.sh papa_view ./blender.exe -b -t 6 --python bakony_ac/papa_view.py ) > cache_papa/shots/view.log 2>&1
echo "shots rc $? n $(ls cache_papa/shots/*.jpg 2>/dev/null | wc -l) $(date '+%F %T')" > cache_papa/shots.done
