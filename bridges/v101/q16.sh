# q16.sh: box aj101g = road 8's 2x2 start east of Ajka again (concrete barrier in the taper, no give-way line across); c_ renders. Marker q16.done
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101
until [ -f $V/q15.done ]; do sleep 60; done
while tasklist | grep -qi "acs.exe"; do sleep 120; done
bash bridges/v100b/box.sh ajka aj101g 17250,3250,17650,3600 > $V/q16_box.log 2>&1
while tasklist | grep -qi "acs.exe"; do sleep 120; done
RAD=300 bash $V/rv.sh vtaper.json out_boxtest/aj101g/ac_track c_ > $V/q16_r1.log 2>&1
date > $V/q16.done
