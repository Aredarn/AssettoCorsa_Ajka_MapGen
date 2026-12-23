cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh; until [ -f bridges/v103/q4.done ]; do sleep 15; done
game 5000; NOSHADOW=1 RAD=220 NOTREE= bash bridges/v101/rv.sh v103e.json out_boxtest/vc_varoslod2/ac_track vt1_ > bridges/v103/rv8.log 2>&1
game 5000; NOSHADOW=1 RAD=220 NOTREE= bash bridges/v101/rv.sh v103e.json out_merged/ajka_bakony_v102 vt0_ > bridges/v103/rv9.log 2>&1; date > bridges/v103/q5.done
