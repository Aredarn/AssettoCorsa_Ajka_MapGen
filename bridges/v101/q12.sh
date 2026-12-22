# q12.sh: b_ taper renders from v100 (road 8's dual start east of Ajka). Marker q12.done
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101
while tasklist | grep -qi "acs.exe"; do sleep 120; done
RAD=300 bash $V/rv.sh vtaper.json out_merged/ajka_bakony_v100 b_ > $V/q12_r1.log 2>&1
date > $V/q12.done
