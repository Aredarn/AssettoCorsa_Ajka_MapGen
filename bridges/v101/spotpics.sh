# spotpics.sh <region> <half m> <out prefix>: plan views of every hard spot in a lane, 18 to a picture, numbered as in <prefix>_list.txt
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; declare -A N=([ajka]=ajka_devecser [ajka_ext]=ajka_ext [bakony2]=bakony_region [papa]=papa_region [veszprem]=veszprem_region)
P=../5.3/python/bin/python.exe; V=bridges/v101; grep "IN THE LANE" $V/check_onroad_$1.txt | grep -v "  plants\|  explained\|  ground" > $3_list.txt
grep -o "(-\?[0-9.]*, -\?[0-9.]*)" $3_list.txt | tr -d "() " > $3_xy.txt; n=0
split -l 18 -d $3_xy.txt $3_part_
for p in $3_part_*; do $P $V/guarded.py --most 3000 --log $V/guard_checks.log -- $P -X utf8 $V/topmany.py out_merged/ajka_bakony_v101/${N[$1]}_scenery.kn5 $2 $3_$n.png $(cat $p) < /dev/null 2>&1 | grep -v rc.0; n=$((n+1)); done; ls $3_*.png
