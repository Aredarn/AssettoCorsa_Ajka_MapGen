cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh; until [ -f bridges/v102/vb3.done ]; do sleep 5; done
export NOSHADOW=1 RAD=250 NOTREE=1; O=out_merged/ajka_bakony_v101
for j in "v102a.json out_boxtest/va1/ac_track n_" "v102b.json out_boxtest/va3/ac_track n_" "v102a.json $O o_" "v102b.json $O o_"; do set -- $j; game 5000; bash bridges/v101/rv.sh $1 $2 pa_$3; done
date > bridges/v102/pics1.done
