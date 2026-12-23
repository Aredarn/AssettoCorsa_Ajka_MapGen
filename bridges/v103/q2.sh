cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh
game 5000; NOSHADOW=1 RAD=200 NOTREE=1 bash bridges/v101/rv.sh v103b.json out_boxtest/vc_hatso/ac_track vh1_ > bridges/v103/rv2.log 2>&1
game 5000; NOSHADOW=1 RAD=200 NOTREE=1 bash bridges/v101/rv.sh v103b.json out_merged/ajka_bakony_v102 vh0_ > bridges/v103/rv3.log 2>&1
game 6000; bash bridges/v101/boxm.sh papa vc_skanyar "900,21000,3100,22150" > bridges/v103/vc_skanyar.txt 2>&1; echo "$(date '+%F %T') $(ls out_boxtest/vc_skanyar/ac_track/*scenery.kn5 2>/dev/null | wc -l) kn5" > bridges/v103/vc_skanyar.done
game 5000; NOSHADOW=1 RAD=300 NOTREE=1 bash bridges/v101/rv.sh v103c.json out_boxtest/vc_skanyar/ac_track vs1_ > bridges/v103/rv4.log 2>&1
game 5000; NOSHADOW=1 RAD=300 NOTREE=1 bash bridges/v101/rv.sh v103c.json out_merged/ajka_bakony_v102 vs0_ > bridges/v103/rv5.log 2>&1
