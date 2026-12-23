cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh; P="../5.3/python/bin/python.exe -X utf8 -W ignore"
until [ -f cache_v100/data_v103.done ]; do sleep 20; done
cp cache_shared/road_dz.json bridges/bak102/road_dz.json.0; $P road_heights.py < /dev/null > bridges/v103/road_dz_run.txt 2>&1; $P rails.py < /dev/null > bridges/v103/rails_run.txt 2>&1; $P paint_plan.py < /dev/null > bridges/v103/paint_run.txt 2>&1
game 6000; bash bridges/v101/boxm.sh veszprem vc_arena "32350,-450,33650,1350;31200,500,31900,1100" > bridges/v103/vc_arena.txt 2>&1; echo "$(date '+%F %T') $(ls out_boxtest/vc_arena/ac_track/*scenery.kn5 2>/dev/null | wc -l) kn5, $(grep -c Traceback bridges/v100b/box_vc_arena.log) tracebacks" > bridges/v103/vc_arena.done
game 5000; NOSHADOW=1 RAD=300 NOTREE=1 bash bridges/v101/rv.sh v103d.json out_boxtest/vc_arena/ac_track va1_ > bridges/v103/rv6.log 2>&1; date > bridges/v103/q3.done
