# q14.sh: c_ house-overlap renders from box aj101d (v101 code) and b_ from v100. Marker q14.done
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101
until [ -f $V/q13.done ]; do sleep 60; done
while tasklist | grep -qi "acs.exe"; do sleep 120; done
RAD=150 bash $V/rv.sh vhouse.json out_boxtest/aj101d/ac_track c_ > $V/q14_r1.log 2>&1
RAD=150 bash $V/rv.sh vhouse.json out_merged/ajka_bakony_v100 b_ > $V/q14_r2.log 2>&1
date > $V/q14.done
