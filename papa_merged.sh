#!/usr/bin/env bash
# papa's part of the merged map: ground above roads, then all pictures with every region's far hills. marker cache_papa/merged.done
R=/g/SteamLibrary/steamapps/common/Blender/bakony_ac; cd $R || exit 1; W=$(cygpath -m $R); rm -f cache_papa/merged.done; L=cache_papa/build_logs
M=out_merged/ajka_bakony; A="$M/ajka_devecser_scenery.kn5 $M/ajka_ext_scenery.kn5 $M/bakony_region_scenery.kn5 $M/papa_region_scenery.kn5"
bash run_heavy.sh papa_over ../5.3/python/bin/python.exe -X utf8 papa_over.py $L/over.json $M/papa_region_scenery.kn5 -- $A > $L/over.txt 2>&1; a=$?
( cd .. && FARALL=1 RAD=300 FILES="$(for f in $A; do printf '%s;' $W/$f; done | sed 's/;$//')" OUTP=$W/cache_papa/shots_m/ bash bakony_ac/run_heavy.sh papa_view ./blender.exe -b -t 6 --python bakony_ac/papa_view.py ) > cache_papa/shots_m/view.log 2>&1
echo "over rc $a view rc $? n $(ls cache_papa/shots_m/*.jpg | wc -l) $(date '+%F %T')" > cache_papa/merged.done
