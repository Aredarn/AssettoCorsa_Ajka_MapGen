# resume_a.sh: v102 part a went on by hand at 'void under the horizon, pass 2' (the hole patch before it had run out of memory)
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh
V=bridges/v102; W=out_merged/ajka_bakony_v102; V1=out_merged/ajka_bakony_v101; K=veszprem_region_scenery.kn5; P=../5.3/python/bin/python.exe
say() { echo "$(date '+%F %T') $*" | tee -a $V/chain.log; }
A="$W/ajka_devecser_scenery.kn5 $W/ajka_ext_scenery.kn5 $W/bakony_region_scenery.kn5 $W/papa_region_scenery.kn5"
say "holes at veszprem's borders, with less memory"
chk patch 6500 $P -X utf8 $V/addpatch_lm.py $W/_patch.tmp $W/$K $A > $V/patch_lm.txt 2>&1 || { say "STOPPED: addpatch_lm, see $V/patch_lm.txt"; exit 1; }
[ ! -f $W/_patch.tmp ] || mv -f $W/_patch.tmp $W/$K
for k in ajka_devecser ajka_ext bakony_region papa_region; do [ $W/${k}_scenery.kn5 -ef $V1/${k}_scenery.kn5 ] || { say "STOPPED: $k is not v101's file"; exit 1; }; done
say "$(tail -4 $V/patch_lm.txt | tr '\n' ' ' | cut -c1-300)"; date > $V/ok_merge
bash $V/chain.sh a >> $V/run_a.txt 2>&1
