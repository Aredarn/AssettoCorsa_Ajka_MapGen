# box.sh <track> <name> <x0,y0,x1,y1>
cd /g/SteamLibrary/steamapps/common/Blender; B=bakony_ac
TRACK=$1 BOXN=$2 BOX=$3 bash $B/run_heavy.sh box_$2 ./blender.exe -b --python $B/bridges/v101/boxm.py > $B/bridges/v100b/box_$2.log 2>&1
grep -nE "Traceback|Error|skipped|failed" $B/bridges/v100b/box_$2.log | head; tail -3 $B/bridges/v100b/box_$2.log | cut -c1-600; ls $B/out_boxtest/$2/ac_track/*.kn5
