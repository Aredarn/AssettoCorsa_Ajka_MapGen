# q5.sh: Marko once more with the final code (grass banks, W-beam instead of concrete), its pictures
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101; rm -f $V/run_mk101.txt $V/q5.done
bash bridges/v100b/box.sh veszprem mk101 24350,1450,25550,2250 > $V/run_mk101.txt 2>&1
NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vmk101.json out_boxtest/mk101/ac_track mk101_ >> $V/run_mk101.txt 2>&1
date > $V/q5.done
