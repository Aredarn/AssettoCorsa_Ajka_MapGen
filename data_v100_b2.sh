#!/usr/bin/env bash
# v100 measurement data: papa and ajka_ext (new roads only where the script allows it), then veszprem. One lock job at a time, map-build-2's jobs first,
# nothing starts while the game (acs.exe) runs. log cache_v100/data.log, marker cache_v100/data.done
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; PY=../5.3/python/bin/python.exe; rm -f cache_v100/data_b2.done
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
r=bakony2
step $r trees aerial_trees.py
step $r mw    mly_open.py ways
step $r mf    mly_open.py fetch
step $r mb    mly_open.py build
echo "B2 DONE $(date '+%F %T')" | tee cache_v100/data_b2.done
