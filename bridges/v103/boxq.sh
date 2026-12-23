# boxq.sh: v103's first test boxes, one after the other, each under the heavy lock, none while a game runs. Markers bridges/v103/<name>.done
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh
one() { game 6000; bash bridges/v101/boxm.sh $1 $2 "$3" > bridges/v103/$2.txt 2>&1; echo "$(date '+%F %T') $(ls -la out_boxtest/$2/ac_track/*scenery.kn5 2>/dev/null | wc -l) kn5, $(grep -c Traceback bridges/v100b/box_$2.log) tracebacks" > bridges/v103/$2.done; }
one ajka vc_varoslod "10900,4300,13200,5500"
one bakony2 vc_hatso "28000,26700,29000,27900"
