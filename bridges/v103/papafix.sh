# mends the holes at papa's borders (the first run read nothing of papa, see addpatch_lm.py), between two steps of the chain
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; L=out_ajka/heavy.lock; W=out_merged/ajka_bakony_v103; P=../5.3/python/bin/python.exe
until mkdir $L 2>/dev/null; do sleep 1; done; echo "$$ papafix $(date '+%F %T')" > $L/info; trap 'rm -rf out_ajka/heavy.lock' EXIT
sleep 6; date; ls -la $W/papa_region_scenery.kn5
RIM=out_papa/ac_track/papa_region_scenery.kn5 $P bridges/v101/guarded.py --most 7500 --log bridges/v101/guard_checks.log -- $P -X utf8 bridges/v102/addpatch_lm.py $W/_patch.tmp $W/papa_region_scenery.kn5 $W/ajka_devecser_scenery.kn5 $W/ajka_ext_scenery.kn5 $W/bakony_region_scenery.kn5 $W/papa_region_scenery.kn5#rim < /dev/null; rc=$?
echo "rc $rc"; [ $rc = 0 ] && [ -s $W/_patch.tmp ] && mv -f $W/_patch.tmp $W/papa_region_scenery.kn5; ls -la $W/papa_region_scenery.kn5; echo end
