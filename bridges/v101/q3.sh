# q3.sh: ring boxes again (with the inputs of the bridge heights dumped), then Papa's bridge over the loop, then both main bridges
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101; rm -f $V/run_ring101.txt $V/run_papa101.txt $V/run_mk101.txt $V/run_bk101b.txt
export BRIDGE_DUMP=G:/SteamLibrary/steamapps/common/Blender/bakony_ac/bridges/v101/bdump_ring.pkl
bash $V/boxm.sh veszprem ring101 "28150,-850,28750,-350;31350,-2850,31950,-2250;33150,-150,33750,450;25700,950,27000,1750" > $V/run_ring101.txt 2>&1
unset BRIDGE_DUMP
NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vring101.json out_boxtest/ring101/ac_track r101_ >> $V/run_ring101.txt 2>&1
bash bridges/v100b/box.sh papa pp101 10850,4750,11600,5400 > $V/run_papa101.txt 2>&1
NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vpapa101.json out_boxtest/pp101/ac_track pp101_ >> $V/run_papa101.txt 2>&1
bash $V/pair.sh
