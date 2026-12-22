# q4.sh (after q3): road 73's bridge with the roundabout brought up, and the bridges that were good (Herend, Varoslod) before / after
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101; rm -f $V/run_r73.txt $V/run_he.txt
until [ "$(grep -c '^view' $V/run_bk101b.txt 2>/dev/null || echo 0)" -ge 7 ]; do sleep 10; done
bash $V/boxm.sh veszprem r73 "28150,-850,28750,-350;31350,-2850,31950,-2250" > $V/run_r73.txt 2>&1
NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vring73.json out_boxtest/r73/ac_track r73_ >> $V/run_r73.txt 2>&1
bash bridges/v100b/box.sh ajka he101 18500,2550,19050,3100 > $V/run_he.txt 2>&1
NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vherend.json out_boxtest/he101/ac_track he101_ >> $V/run_he.txt 2>&1
bash bridges/v100b/box.sh ajka va101 11400,4750,11950,5300 >> $V/run_he.txt 2>&1
NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vvaros.json out_boxtest/va101/ac_track va101_ >> $V/run_he.txt 2>&1
NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vherend.json out_merged/ajka_bakony_v100 v100_ >> $V/run_he.txt 2>&1
NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vvaros.json out_merged/ajka_bakony_v100 v100_ >> $V/run_he.txt 2>&1
date > $V/q4.done
