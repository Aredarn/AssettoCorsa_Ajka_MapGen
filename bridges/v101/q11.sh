# q11.sh: road 73's and the east ring bridge once more (the median rail whole), the wires
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101; rm -f $V/q11*.done; P=../5.3/python/bin/python.exe
bash $V/boxm.sh veszprem ve105 "31350,-2850,31950,-2250;33150,-150,33750,550;32650,-350,33100,150" > $V/run_ve105.txt 2>&1
bash run_heavy.sh onroad $P -X utf8 $V/onroad.py $V/onroad_ve105.txt --ref out_boxtest/ve105/onroad_ref.npz out_boxtest/ve105/ac_track/veszprem_region_scenery.kn5 > $V/onroad_ve105.log 2>&1
date > $V/q11a.done
NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vtwo.json out_boxtest/ve105/ac_track v5_ >> $V/run_ve105.txt 2>&1
date > $V/q11.done
