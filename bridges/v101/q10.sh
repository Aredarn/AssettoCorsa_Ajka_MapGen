# q10.sh: last small test of the wires and the two Ajka buildings
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101; rm -f $V/q10*.done; P=../5.3/python/bin/python.exe
bash $V/boxm.sh ajka aj104 "4550,-600,5050,-100" > $V/run_aj104.txt 2>&1
bash run_heavy.sh onroad $P -X utf8 $V/onroad.py $V/onroad_aj104.txt --ref out_boxtest/aj104/onroad_ref.npz out_boxtest/aj104/ac_track/ajka_devecser_scenery.kn5 > $V/onroad_aj104.log 2>&1
date > $V/q10a.done
bash $V/boxm.sh veszprem ve104 "31350,-2850,31950,-2250;33150,-150,33750,550;32650,-350,33100,150" > $V/run_ve104.txt 2>&1
bash run_heavy.sh onroad $P -X utf8 $V/onroad.py $V/onroad_ve104.txt --ref out_boxtest/ve104/onroad_ref.npz out_boxtest/ve104/ac_track/veszprem_region_scenery.kn5 > $V/onroad_ve104.log 2>&1
date > $V/q10.done
