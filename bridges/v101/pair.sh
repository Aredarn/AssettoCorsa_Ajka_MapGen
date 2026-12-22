# pair.sh: the Marko and Burger King boxes with the current code, and their pictures
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101
bash bridges/v100b/box.sh veszprem mk101 24550,1500,25350,2250 > $V/run_mk101.txt 2>&1
NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vmk101.json out_boxtest/mk101/ac_track mk101_ >> $V/run_mk101.txt 2>&1
bash bridges/v100b/box.sh veszprem bk101b 32550,-450,33200,250 > $V/run_bk101b.txt 2>&1
NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vbk101.json out_boxtest/bk101b/ac_track bk101b_ >> $V/run_bk101b.txt 2>&1
date
