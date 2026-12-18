#!/usr/bin/env bash
# data of the v100 region links
# (map-build-2, 2026-12-15: "please let mine through before queueing further steps").
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac
PY=../5.3/python/bin/python.exe
busy() {
  [ -d out_ajka/heavy.lock ] && return 0
  for p in /proc/[0-9]*; do
    a=$(tr '\0' ' ' < $p/cmdline 2>/dev/null) || continue
    case "$a" in "bash "*run_heavy.sh\ *) return 0;; esac
  done
  return 1
}
step() {
  l=$1; shift
  while busy; do sleep 45; done
  echo "=== $l $(date '+%F %T')"; bash run_heavy.sh links_$l $PY -X utf8 v100_run.py links "$@"; echo "=== rc $?"
}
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
echo "DATA DONE $(date '+%F %T')" | tee cache_links/data.done
