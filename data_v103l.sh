#!/usr/bin/env bash
# the light data steps of data_v103.sh (network and small files), without the heavy lock; the two measuring steps after them wait for it
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; PY=../5.3/python/bin/python.exe; rm -f cache_v100/data_v103.done
step() { l=$1; h=$2; shift 2; [ -f cache_v100/ok_v103_veszprem_$l ] && return; echo "=== $l $(date '+%F %T')"; if [ $h = 1 ]; then bash run_heavy.sh v103_$l $PY -X utf8 v100_run.py veszprem "$@" < /dev/null; else $PY -X utf8 v100_run.py veszprem "$@" < /dev/null; fi; rc=$?; echo "=== rc $rc $l"; [ $rc = 0 ] && touch cache_v100/ok_v103_veszprem_$l; }
step prefetch 0 prefetch_area.py
step caches 0 caches
step ms 0 ms_area.py
step alt 0 alt veszprem_corridor.json
step mw 0 mly_open.py ways
step mf 0 mly_open.py fetch
step mb 0 mly_open.py build
step mr 0 mly_open.py rails
step ms2 0 mly_open.py segments
step rw 1 road_widths.py --areas
step trees 1 aerial_trees.py
echo "DATA V103 DONE $(date '+%F %T'), $(ls cache_v100/ok_v103_veszprem_* 2>/dev/null | wc -l) of 11 steps ok" | tee cache_v100/data_v103.done
