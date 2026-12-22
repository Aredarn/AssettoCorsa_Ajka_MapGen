# q8.sh: every bridge again, with nothing on the carriageways
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101; rm -f $V/q8.done; P=../5.3/python/bin/python.exe
bash $V/boxm.sh veszprem ve102 "28150,-850,28750,-350;31350,-2850,31950,-2250;33150,-150,33750,450;25700,950,27000,1750;32650,-350,33100,150;24450,1500,25350,2150" > $V/run_ve102.txt 2>&1
bash run_heavy.sh onroad $P -X utf8 $V/onroad.py $V/onroad_ve102.txt --ref out_boxtest/ve102/onroad_ref.npz out_boxtest/ve102/ac_track/veszprem_region_scenery.kn5 > $V/onroad_ve102.log 2>&1
date > $V/q8a.done
for v in vring101 vbk101 vmk101; do NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh $v.json out_boxtest/ve102/ac_track v2_ >> $V/run_ve102.txt 2>&1; done
date > $V/q8b.done
bash $V/boxm.sh ajka aj102 "18550,2600,19000,3050;11450,4800,11900,5250;4550,-600,5050,-100" > $V/run_aj102.txt 2>&1
bash run_heavy.sh onroad $P -X utf8 $V/onroad.py $V/onroad_aj102.txt --ref out_boxtest/aj102/onroad_ref.npz out_boxtest/aj102/ac_track/ajka_devecser_scenery.kn5 > $V/onroad_aj102.log 2>&1
for v in vherend vvaros vsig; do NOSHADOW=1 RAD=300 NOTREE=1 bash $V/rv.sh $v.json out_boxtest/aj102/ac_track v2_ >> $V/run_aj102.txt 2>&1; done
date > $V/q8.done
