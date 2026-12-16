#!/usr/bin/env bash
# the papa region's build and its measurements, one lock job at a time. Detached; marker cache_papa/build.done
# starts only when: the data chain finished with every rc 0, map-build-2's v98 package is finished, and nobody else
# holds the heavy lock or waits for it.
R=/g/SteamLibrary/steamapps/common/Blender/bakony_ac; cd $R || exit 1
PY=../5.3/python/bin/python.exe; L=cache_papa/build_logs; mkdir -p $L; rm -f cache_papa/build.done
end() { echo "$1 $(date '+%F %T')" | tee cache_papa/build.done; exit $2; }
busy() {
  [ -d out_ajka/heavy.lock ] && return 0
  for p in /proc/[0-9]*; do
    a=$(tr '\0' ' ' < $p/cmdline 2>/dev/null) || continue
    case "$a" in "bash "*run_heavy.sh\ *) return 0;; esac
  done
  return 1
}
heavy() { l=$1; shift; while busy; do sleep 30; done; bash run_heavy.sh papa_$l "$@"; }
# cache_papa/go: made once the FINAL ajka and ajka_ext kn5s (whole map at lambda 100, 2026-12-16) are in place
until [ -f cache_papa/data.done ] && [ -f cache_papa/go ]; do sleep 30; done
echo "inputs ready $(date '+%F %T')"
n=$(grep -c '^=== rc 0' cache_papa/data2.log); m=$(grep -c '^=== rc' cache_papa/data2.log)
[ "$n" = 7 ] && [ "$m" = 7 ] || end "STOPPED: data steps ok $n of $m (7 expected)" 2
A=out_ajka/ac_track/ajka_devecser_scenery.kn5; E=out_ajka_ext/ac_track/ajka_ext_scenery.kn5
[ -f $A ] && [ -f $E ] || end "STOPPED: a fit_to kn5 is missing" 2
# both must be newer than the second papa build, else the new files are not there yet
[ $A -nt cache_papa/b2_start ] && [ $E -nt cache_papa/b2_start ] || end "STOPPED: ajka or ajka_ext kn5 is still the old one" 2
while busy; do sleep 30; done
# the second build is kept beside the new one
if [ -e out_papa ]; then
  [ -e out_papa_b2_l100 ] && end "STOPPED: out_papa and out_papa_b2_l100 are both there, look first" 2
  mv out_papa out_papa_b2_l100 || end "STOPPED: could not move out_papa aside" 2
  mkdir -p cache_papa/b2 && cp -r cache_papa/build_logs cache_papa/shots cache_papa/terrain_footprint.npz cache_papa/b2/
fi
W=$(cygpath -m $R)
powershell -NoProfile -ExecutionPolicy Bypass -File $W/bridges/guard.ps1 -log $W/$L/guard.log & GRD=$!
echo "build start $(date '+%F %T')"
( cd .. && BRIDGE_DUMP=$W/cache_papa/bridge_dump.pkl TRACK=papa bash bakony_ac/run_heavy.sh papa_build ./blender.exe -b --python bakony_ac/build_track.py ) > $L/build.log 2>&1
rc=$?; kill $GRD
echo "build rc $rc $(date '+%F %T')"
K=$(ls out_papa/ac_track/*scenery.kn5 2>/dev/null | head -1)
grep -q Traceback $L/build.log && end "BUILD FAILED: traceback" 3
[ -n "$K" ] || end "BUILD FAILED: no scenery kn5" 3
# the carriageway over both seams (papa_join.py): the joined file takes the built one's place, that one stays in out_papa/pre_join
mkdir -p out_papa/joined out_papa/pre_join; J=out_papa/joined/$(basename $K)
heavy join $PY -W ignore -X utf8 papa_join.py $J $K $A $E > $L/join.txt 2>&1 && grep -q "added 2" $L/join.txt || end "JOIN FAILED, see join.txt" 3
mv $K out_papa/pre_join/ && mv $J $K; echo "joined"
heavy check $PY -X utf8 papa_check.py $L/check.json $A $E $K > $L/check.txt 2>&1; echo "check rc $?"
heavy lidar $PY -X utf8 bridges/v98/lidar.py $L/lidar.json $K > $L/lidar.txt 2>&1; echo "lidar rc $?"
heavy seam_a $PY -X utf8 papa_seamline.py 1.75 1.98 -- $A $E $K > $L/seam_a.txt 2>&1; echo "seam a rc $?"
heavy seam_b $PY -X utf8 papa_seamline.py 50.0 50.2 -- $A $E $K > $L/seam_b.txt 2>&1; echo "seam b rc $?"
# holes and gaps: papa_after.sh, after the merge (the user wants the build sooner, 2026-12-16)
end "PAPA BUILD AND CHECKS DONE" 0
