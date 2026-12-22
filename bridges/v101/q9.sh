# q9.sh: the bridges once more after the second round of fixes
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101; rm -f $V/q9*.done; P=../5.3/python/bin/python.exe
until [ -f $V/q8.done ]; do sleep 5; done
bash $V/boxm.sh veszprem ve103 "28150,-850,28750,-350;31350,-2850,31950,-2250;33150,-150,33750,450;25700,950,27000,1750;32650,-350,33100,150;24450,1500,25350,2150" > $V/run_ve103.txt 2>&1
bash run_heavy.sh onroad $P -X utf8 $V/onroad.py $V/onroad_ve103.txt --ref out_boxtest/ve103/onroad_ref.npz out_boxtest/ve103/ac_track/veszprem_region_scenery.kn5 > $V/onroad_ve103.log 2>&1
date > $V/q9a.done
for v in vring101 vbk101 vmk101; do NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh $v.json out_boxtest/ve103/ac_track v3_ >> $V/run_ve103.txt 2>&1; done
date > $V/q9.done
