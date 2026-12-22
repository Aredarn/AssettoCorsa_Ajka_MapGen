cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh; rm -f bridges/v102/skin_stat.done
chk skinstat 7000 ../5.3/python/bin/python.exe -X utf8 bridges/v102/groundskin.py out_merged/ajka_bakony_v101 bridges/v102/skin_test.kn5 > bridges/v102/skin_stat.txt 2>&1; date > bridges/v102/skin_stat.done; tail -8 bridges/v102/skin_stat.txt
