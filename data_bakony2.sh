#!/usr/bin/env bash
# Bakony region (merged map) measurement data, one step after the other (each through run_heavy.sh).
# Run from bakony_ac/:  bash data_bakony2.sh > cache_bakony2/data.log 2>&1
set -u
export TRACK=bakony2
PY=../5.3/python/bin/python.exe
H="bash run_heavy.sh"
step() { echo "=== $1 $(date '+%F %T')"; shift; "$@"; echo "=== rc $?"; }
step ms_buildings   $H b2_ms    $PY ms_area.py
step mly_alt        $H b2_alt   $PY -c "import sys,json,os;sys.path.insert(0,'.');import mly_alt as M;b=json.load(open(os.path.join(M.CACHE,'osm_area.json'),encoding='utf-8'))['bbox'];M.fetch(b);print('mly_alt images',len(M.fetch(None)))"
step road_widths    $H b2_rw    $PY road_widths.py --areas
step road_widths_lp $H b2_rw2   $PY road_widths.py
step aerial_trees   $H b2_trees $PY aerial_trees.py
step mly_ways       $H b2_mw    $PY mly_open.py ways
step mly_fetch      $H b2_mf    $PY mly_open.py fetch
step mly_build      $H b2_mb    $PY mly_open.py build
step mly_rails      $H b2_mr    $PY mly_open.py rails
step mly_segments   $H b2_ms2   $PY mly_open.py segments
echo "DATA DONE $(date '+%F %T')"
