# q17.sh: small boxes in bakony2 (road 8's 2x2, Herend side) and papa (town signals, power lines) with all the v101 code. Marker q17.done
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101
while tasklist | grep -qi "acs.exe"; do sleep 120; done
bash bridges/v100b/box.sh bakony2 b101a 22600,1450,23200,1950 > $V/q17_b.log 2>&1
while tasklist | grep -qi "acs.exe"; do sleep 120; done
bash bridges/v100b/box.sh papa p101a -3700,22800,-3100,23300 > $V/q17_p.log 2>&1
date > $V/q17.done
