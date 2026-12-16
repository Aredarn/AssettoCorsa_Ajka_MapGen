#!/usr/bin/env bash
# "papa" region measurement data, one step after the other, each through run_heavy.sh (the shared lock).
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac
PY=../5.3/python/bin/python.exe
step() { l=$1; shift; echo "=== $l $(date '+%F %T')"; bash run_heavy.sh papa_$l $PY -X utf8 papa_run.py "$@"; echo "=== rc $?"; }
rm -f cache_papa/data.done
step prefetch prefetch_area.py
step caches   caches
step ms       ms_area.py
step alt      alt
step rw       road_widths.py --areas
step rw_loop  road_widths.py
step trees    aerial_trees.py
step mw       mly_open.py ways
step mf       mly_open.py fetch
step mb       mly_open.py build
step mr       mly_open.py rails
step ms2      mly_open.py segments
echo "DATA DONE $(date '+%F %T')" | tee cache_papa/data.done
