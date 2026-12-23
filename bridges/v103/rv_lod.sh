# rv.sh <views.json in v101> <kn5 dir> <prefix>  (renders into bridges/v101/)
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; tasklist | grep -qiE "acs.exe|AssettoCorsa|acc.exe" && { echo game runs; exit 1; }
VIEWS=$(cygpath -m $PWD/bridges/v101/$1) DIR=$2 OUTP=$(cygpath -m $PWD/bridges/v101)/$3 RAD=${RAD:-120} NOTREE=${NOTREE-1} bash run_heavy.sh view ../5.3/python/bin/python.exe bridges/v101/guarded.py --most 10000 --log bridges/v101/guard_checks.log -- ../blender.exe -b -t 6 --factory-startup -P bridges/v103/view_lod.py 2>&1 | grep -E "^view|Traceback|Error|assert"
