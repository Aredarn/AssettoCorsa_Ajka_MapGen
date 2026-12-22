# q13.sh: waits until the game is closed, then the last test piece (Burger King, east ring bridge, road 73) and its pictures
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101; rm -f $V/q13*.done; P=../5.3/python/bin/python.exe
game() { while tasklist | grep -qi "acs.exe"; do sleep 20; done; }
game; sleep 45; game; date > $V/q13s.done
bash $V/boxm.sh veszprem ve106 "31350,-2850,31950,-2250;33300,0,33600,300;32650,-350,33100,150" > $V/run_ve106.txt 2>&1
game; NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vtwo.json out_boxtest/ve106/ac_track v6_ >> $V/run_ve106.txt 2>&1
game; NOSHADOW=1 RAD=250 NOTREE=1 bash $V/rv.sh vbk101.json out_boxtest/ve106/ac_track v6_ >> $V/run_ve106.txt 2>&1
date > $V/q13a.done
game; bash run_heavy.sh onroad $P -X utf8 $V/onroad.py $V/onroad_ve106.txt --ref out_boxtest/ve106/onroad_ref.npz out_boxtest/ve106/ac_track/veszprem_region_scenery.kn5 > $V/onroad_ve106.log 2>&1
date > $V/q13.done
