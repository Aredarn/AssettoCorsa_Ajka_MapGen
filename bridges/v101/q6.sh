# q6.sh: no power pole in a median (road 8 before Veszprem, the ring road at road 73)
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101; rm -f $V/q6.done
bash $V/boxm.sh veszprem med101 "25700,950,26900,1750;31350,-2850,31950,-2250" > $V/run_med101.txt 2>&1
NOSHADOW=1 RAD=300 NOTREE=1 bash $V/rv.sh vmed.json out_boxtest/med101/ac_track med101_ >> $V/run_med101.txt 2>&1
date > $V/q6.done
