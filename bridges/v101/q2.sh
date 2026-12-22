# q2.sh: before pictures (v100), Ajka box test builds (signals + power plant, poles), after pictures. Marker bridges/v101/q2.done
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101
game() { while tasklist | grep -qi "acs.exe"; do sleep 120; done; }
game; RAD=450 bash $V/rv.sh vsig.json out_merged/ajka_bakony_v100 b_ > $V/q2_r1.log 2>&1
game; RAD=450 bash $V/rv.sh vgyar.json out_merged/ajka_bakony_v100 b_ > $V/q2_r2.log 2>&1
game; RAD=450 bash $V/rv.sh vpow.json out_merged/ajka_bakony_v100 b_ > $V/q2_r3.log 2>&1
game; bash bridges/v100b/box.sh ajka aj101a 4300,-1500,5100,-100 > $V/q2_box_a.log 2>&1
game; bash bridges/v100b/box.sh ajka aj101b 3300,-4700,4100,-3900 > $V/q2_box_b.log 2>&1
game; ONLY=sig_aj1_drive,sig_aj1_air,sig_aj2_drive,sig_aj2_air RAD=450 bash $V/rv.sh vsig.json out_boxtest/aj101a/ac_track a_ > $V/q2_r4.log 2>&1
game; RAD=450 bash $V/rv.sh vgyar.json out_boxtest/aj101a/ac_track a_ > $V/q2_r5.log 2>&1
game; RAD=450 bash $V/rv.sh vpow.json out_boxtest/aj101b/ac_track a_ > $V/q2_r6.log 2>&1
date > $V/q2.done
