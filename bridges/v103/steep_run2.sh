cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh; P=../5.3/python/bin/python.exe; V=bridges/v103
for k in ajka_devecser ajka_ext bakony_region papa_region; do for d in ajka_bakony_v103 ajka_bakony_v102; do game; chk steep_$k 5000 $P -X utf8 -W ignore $V/steep_asph.py out_merged/$d/${k}_scenery.kn5 $V/steep_${d}_$k.txt > /dev/null 2>&1; echo "$k $d $(wc -l < $V/steep_${d}_$k.txt)"; done; done
echo end
