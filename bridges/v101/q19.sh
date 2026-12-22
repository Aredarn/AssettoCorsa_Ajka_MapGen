#!/bin/bash
# v101 point 9: read-only checks on the v100 kn5s
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac
P=../5.3/python/bin/python.exe
W=out_merged/ajka_bakony_v100
$P -X utf8 bridges/v101/texalpha.py $W/ajka_devecser_scenery.kn5 > bridges/v101/texalpha_v100.txt 2>&1
$P -X utf8 bridges/v101/dupgeo.py $W/ajka_devecser_scenery.kn5 $W/ajka_ext_scenery.kn5 $W/bakony_region_scenery.kn5 $W/papa_region_scenery.kn5 $W/veszprem_region_scenery.kn5 > bridges/v101/dupgeo_v100.txt 2>&1
echo q19 done
