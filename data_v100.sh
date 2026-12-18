#!/usr/bin/env bash
# v100 measurement data: papa and ajka_ext (new roads only where the script allows it), then veszprem. One lock job at a time, map-build-2's jobs first,
# nothing starts while the game (acs.exe) runs. log cache_v100/data.log, marker cache_v100/data.done
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; PY=../5.3/python/bin/python.exe; rm -f cache_v100/data.done
busy() {
  [ -d out_ajka/heavy.lock ] && return 0
  tasklist //FI "IMAGENAME eq acs.exe" 2>/dev/null | grep -qi acs.exe && return 0
  for p in /proc/[0-9]*; do
    a=$(tr '\0' ' ' < $p/cmdline 2>/dev/null) || continue
    case "$a" in "bash "*run_heavy.sh\ *) return 0;; esac
  done
  return 1
}
step() { r=$1; l=$2; shift 2; [ -f cache_v100/ok_${r}_$l ] && return; while busy; do sleep 45; done; echo "=== $r $l $(date '+%F %T')"; bash run_heavy.sh ${r}_$l $PY -X utf8 v100_run.py $r "$@"; rc=$?; echo "=== rc $rc $r $l"; [ $rc = 0 ] && touch cache_v100/ok_${r}_$l; }
for r in papa ajka_ext veszprem; do
  case $r in papa) c=links_corridor.json;; ajka_ext) c=south_corridor.json;; *) c=veszprem_corridor.json;; esac
  [ $r = veszprem ] && step $r prefetch prefetch_area.py
  step $r caches caches
  step $r ms     ms_area.py
  step $r alt    alt $c
  step $r rw     road_widths.py --areas
  [ $r = veszprem ] && step $r rw_loop road_widths.py
  step $r trees  aerial_trees.py
  step $r mw     mly_open.py ways
  step $r mf     mly_open.py fetch
  step $r mb     mly_open.py build
  step $r mr     mly_open.py rails
  step $r ms2    mly_open.py segments
done
echo "DATA DONE $(date '+%F %T')" | tee cache_v100/data.done
