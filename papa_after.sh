#!/usr/bin/env bash
# papa: holes and gaps on the unmerged region kn5s and the remaining pictures. Started by hand AFTER the merge; marker cache_papa/after.done
R=/g/SteamLibrary/steamapps/common/Blender/bakony_ac; cd $R || exit 1; W=$(cygpath -m $R)
PY=../5.3/python/bin/python.exe; L=cache_papa/build_logs; rm -f cache_papa/after.done
busy() {
  [ -d out_ajka/heavy.lock ] && return 0
  for p in /proc/[0-9]*; do
    a=$(tr '\0' ' ' < $p/cmdline 2>/dev/null) || continue
    case "$a" in "bash "*run_heavy.sh\ *) return 0;; esac
  done
  return 1
}
heavy() { l=$1; shift; while busy; do sleep 30; done; bash run_heavy.sh papa_$l "$@"; }
A=out_ajka/ac_track/ajka_devecser_scenery.kn5; E=out_ajka_ext/ac_track/ajka_ext_scenery.kn5; K=out_papa/ac_track/papa_region_scenery.kn5
heavy holes_a $PY -X utf8 bridges/v98/holes.py $L/holes_ajka.json $A $K > $L/holes_ajka.txt 2>&1; echo "holes ajka rc $?"
heavy holes_e $PY -X utf8 bridges/v98/holes.py $L/holes_ext.json $E $K > $L/holes_ext.txt 2>&1; echo "holes ext rc $?"
heavy gaps $PY -X utf8 papa_gaps.py $L/gaps.json $L/holes_ajka.json,$L/holes_ext.json $A $E out_bakony2/ac_track/bakony_region_scenery.kn5 $K > $L/gaps.txt 2>&1; echo "gaps rc $?"
echo "done $(date '+%F %T')" > cache_papa/after.done
