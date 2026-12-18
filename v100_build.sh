#!/usr/bin/env bash
# v100_build.sh papa|veszprem [check] - one region's build for v100, after ajka, ajka_ext and bakony2 (and papa before veszprem, for the order only).
# Blocking, takes the heavy lock itself (never call it from inside run_heavy.sh). "check": only tells whether it could start.
# The old output is moved to out_<region>_v99, nothing is deleted. Marker cache_v100/build_<region>.done (first word OK or STOPPED / FAILED), logs cache_v100/build_<region>/
R=/g/SteamLibrary/steamapps/common/Blender/bakony_ac; cd $R || exit 1
N=$1; PY=../5.3/python/bin/python.exe; W=$(cygpath -m $R); L=cache_v100/build_$N; M=cache_v100/build_$N.done
case $N in papa|veszprem) ;; *) echo "papa or veszprem"; exit 1;; esac
A=out_ajka/ac_track/ajka_devecser_scenery.kn5; E=out_ajka_ext/ac_track/ajka_ext_scenery.kn5; B=out_bakony2/ac_track/bakony_region_scenery.kn5
end() { echo "$1 $(date '+%F %T')"; [ "$CHECK" ] || echo "$1 $(date '+%F %T')" > $M; exit $2; }
[ "$2" = check ] && CHECK=1
# the data: every step of both chains, and the neighbours' kn5s and ground built after it
for c in data data_b2; do [ -f cache_v100/$c.done ] || end "STOPPED: cache_v100/$c.done is missing" 2; ! grep -q '^=== rc [1-9]' cache_v100/$c.log || end "STOPPED: a step failed in cache_v100/$c.log" 2; done
for f in $A $E $B cache_ajka/terrain_footprint.npz cache_ajka_ext/terrain_footprint.npz cache_bakony2/terrain_footprint.npz; do
  [ -f $f ] || end "STOPPED: $f is missing" 2; [ $f -nt cache_v100/data_b2.done ] || end "STOPPED: $f is older than the v100 data (still v99's)" 2
done
TRACK=$N $PY -W ignore -X utf8 -c "import trackcfg as T; assert T.T['fit_to'] and T.NAME=='$N'" || end "STOPPED: trackcfg.py does not load $N" 2
[ "$CHECK" ] && end "OK: $N could start" 0
rm -f $M; mkdir -p $L
if [ -e out_$N ]; then      # papa's v99 once; after that it is a stopped attempt of v100
  O=out_${N}_v99; if [ $N = veszprem ] || [ -e $O ]; then O=out_${N}_broken_$(date +%m%d_%H%M%S); fi
  mv out_$N $O || end "STOPPED: could not move out_$N aside" 2
fi
heavy() { l=$1; shift; bash run_heavy.sh ${N}_$l "$@"; }
powershell -NoProfile -ExecutionPolicy Bypass -File $W/bridges/guard.ps1 -log $W/$L/guard.log & GRD=$!
echo "build start $(date '+%F %T')"
( cd .. && BRIDGE_DUMP=$W/$L/bridge_dump.pkl TRACK=$N bash bakony_ac/run_heavy.sh ${N}_build ./blender.exe -b --python bakony_ac/build_track.py ) > $L/build.log 2>&1 < /dev/null
rc=$?; kill $GRD; echo "build rc $rc $(date '+%F %T')"
K=$(ls out_$N/ac_track/*scenery.kn5 2>/dev/null | head -1)
grep -q Traceback $L/build.log && end "FAILED: traceback in $L/build.log" 3
[ $rc = 0 ] && [ -n "$K" ] || end "FAILED: rc $rc, kn5 '$K'" 3
if [ $N = papa ]; then      # the carriageway over the loop's two seams with ajka / ajka_ext
  mkdir -p out_papa/joined out_papa/pre_join; J=out_papa/joined/$(basename $K)
  heavy join $PY -W ignore -X utf8 papa_join.py $J $K $A $E > $L/join.txt 2>&1 && grep -q "added 2" $L/join.txt || end "FAILED: join, see $L/join.txt" 3
  mv $K out_papa/pre_join/ && mv $J $K
fi
heavy lidar $PY -X utf8 bridges/v98/lidar.py $L/lidar.json $K > $L/lidar.txt 2>&1; echo "lidar rc $?"
end "OK: $N built" 0
