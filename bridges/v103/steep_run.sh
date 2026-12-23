cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh; P=../5.3/python/bin/python.exe; V=bridges/v103
for d in ajka_bakony_v103 ajka_bakony_v102; do game; chk steep_$d 5000 $P -X utf8 -W ignore $V/steep_asph.py out_merged/$d/veszprem_region_scenery.kn5 $V/steep_$d.txt; done
echo end
