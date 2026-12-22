# q15.sh: box aj101f = the plant yard again (chips / yard textures, substation gravel, shared sign posts, seam spans); c2_ renders. Marker q15.done
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101
until [ -f $V/q14.done ]; do sleep 60; done
while tasklist | grep -qi "acs.exe"; do sleep 120; done
bash bridges/v100b/box.sh ajka aj101f 4550,-1500,5000,-1100 > $V/q15_box.log 2>&1
RAD=450 bash $V/rv.sh vgyar2.json out_boxtest/aj101f/ac_track c2_ > $V/q15_r1.log 2>&1
date > $V/q15.done
