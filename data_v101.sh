#!/usr/bin/env bash
# v101 measurement data for the Veszprem ring road (v100_prep.py osm_names -> veszprem_corridor.json, 337 ways): the same steps as
# data_v100.sh for veszprem. v100's caches are kept in cache_veszprem/v100/. One lock job at a time (run_heavy.sh), nothing starts
# while the game (acs.exe) or another heavy job runs. No build. log cache_v100/data_v101.log, marker cache_v100/data_v101.done
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; PY=../5.3/python/bin/python.exe; rm -f cache_v100/data_v101.done
busy() {
  [ -d out_ajka/heavy.lock ] && return 0
  tasklist //FI "IMAGENAME eq acs.exe" 2>/dev/null | grep -qi acs.exe && return 0
  for p in /proc/[0-9]*; do
    a=$(tr '\0' ' ' < $p/cmdline 2>/dev/null) || continue
    case "$a" in "bash "*run_heavy.sh\ *) return 0;; esac
  done
  return 1
}
step() { r=$1; l=$2; shift 2; [ -f cache_v100/ok_v101_${r}_$l ] && return; while busy; do sleep 45; done; echo "=== $r $l $(date '+%F %T')"; bash run_heavy.sh v101_${r}_$l $PY -X utf8 v100_run.py $r "$@"; rc=$?; echo "=== rc $rc $r $l"; [ $rc = 0 ] && touch cache_v100/ok_v101_${r}_$l; }
r=veszprem; c=veszprem_corridor.json
step $r prefetch prefetch_area.py
step $r caches caches
step $r ms     ms_area.py
step $r alt    alt $c
step $r rw     road_widths.py --areas
step $r trees  aerial_trees.py
step $r mw     mly_open.py ways
step $r mf     mly_open.py fetch
step $r mb     mly_open.py build
step $r mr     mly_open.py rails
step $r ms2    mly_open.py segments
n=$(ls cache_v100/ok_v101_${r}_* 2>/dev/null | wc -l)
echo "DATA V101 DONE $(date '+%F %T'), $n of 11 steps ok" | tee cache_v100/data_v101.done
