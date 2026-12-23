cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh; rm -f bridges/v103/q6.done
game 6000; bash bridges/v101/boxm.sh veszprem vc_arena2 "32350,-450,33650,1350" > bridges/v103/vc_arena2.txt 2>&1
game 6000; bash bridges/v101/boxm.sh ajka vc_varoslod3 "10900,4300,13200,5500" > bridges/v103/vc_varoslod3.txt 2>&1
game 5000; NOSHADOW=1 RAD=250 NOTREE=1 bash bridges/v101/rv.sh v103i.json out_boxtest/vc_arena2/ac_track vp1_ > bridges/v103/rv11.log 2>&1
game 5000; NOSHADOW=1 RAD=220 NOTREE= bash bridges/v101/rv.sh v103e.json out_boxtest/vc_varoslod3/ac_track vt2_ > bridges/v103/rv12.log 2>&1; date > bridges/v103/q6.done
