# q7.sh: the power plant's yard on Gyar utca with the final code
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101; rm -f $V/q7.done
bash bridges/v100b/box.sh ajka aj101h 4450,-1550,5050,-1050 > $V/run_aj101h.txt 2>&1
NOSHADOW=1 RAD=450 bash $V/rv.sh vgyar2.json out_boxtest/aj101h/ac_track h101_ >> $V/run_aj101h.txt 2>&1
NOSHADOW=1 RAD=450 bash $V/rv.sh vgyar.json out_boxtest/aj101h/ac_track h101_ >> $V/run_aj101h.txt 2>&1
date > $V/q7.done
