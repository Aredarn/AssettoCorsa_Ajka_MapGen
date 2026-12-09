#!/usr/bin/env bash
# Bakony region: top up OSM / road widths for Herend + Band, then the first build (with a RAM log)
set -u
cd "$(dirname "$0")"
export TRACK=bakony2
PY=../5.3/python/bin/python.exe
$PY -I -c "import sys;sys.path.insert(0,'.');exec(open('prefetch_area.py',encoding='utf-8').read())" 2>&1 | tail -2
bash run_heavy.sh b2_rw3 $PY road_widths.py --areas 2>&1 | tail -2
( while sleep 30; do tasklist //FI "IMAGENAME eq blender.exe" //FO CSV //NH 2>/dev/null | grep -i blender | awk -F'","' '{gsub(/[^0-9]/,"",$5); print strftime("%T"), $5}' >> out_bakony2/ram.log; done ) &
MON=$!
cd ..
bash bakony_ac/run_heavy.sh build_b2_1 ./blender.exe -b --python bakony_ac/build_track.py > bakony_ac/out_bakony2/build_b2_1.log 2>&1
kill $MON
cd bakony_ac
echo "peak blender RAM (KB): $(sort -k2 -n out_bakony2/ram.log | tail -1)"
tail -1 out_bakony2/build_b2_1.log
