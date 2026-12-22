# q18.sh: renders of the bakony2 / papa boxes (c_) and of v100 (b_). Marker q18.done
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101
until [ -f $V/q17.done ]; do sleep 60; done
for a in "vbak.json out_boxtest/b101a/ac_track c_" "vbak.json out_merged/ajka_bakony_v100 b_" "vpapa.json out_boxtest/p101a/ac_track c_" "vpapa.json out_merged/ajka_bakony_v100 b_"; do
  while tasklist | grep -qi "acs.exe"; do sleep 120; done
  RAD=200 bash $V/rv.sh $a >> $V/q18_r.log 2>&1
done
date > $V/q18.done
