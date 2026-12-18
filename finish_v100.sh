#!/bin/bash
# finish_v100.sh <merged track dir> <work dir>: the steps after merge_regions.py. Neither switch has been tried in the game (2026-12-16):
#   GROUND=1 TELEPORT=1 bash finish_v100.sh ...      both are OFF unless asked for
# GROUND: the drawn grass joined into 2 km tiles (fewer draw calls). TELEPORT: the place list in the app bar (also teleport.py on|off later).
# The input is never written; <work dir> gets its own kn5s, AI lines and traffic. Rim filling (bridges/v99/rim.py, rimpatch.py) comes before this.
set -e
cd G:/SteamLibrary/steamapps/common/Blender/bakony_ac; P=../5.3/python/bin/python.exe; S=$1; W=$2
[ ! -e "$W" ] && [ -d "$S" ] && [ -n "$W" ] && [ ! -e "$W" ]
cp -rl "$S" "$W"
run() { bash run_heavy.sh "$@"; }
step() { for f in "$W"/_s/*.kn5; do if [ -e "$f" ]; then mv -f "$f" "$W/$(basename "$f")"; fi; done; rmdir "$W/_s"; }
mkdir "$W/_s"; run lines $P seam_paint.py "$W" "$W/_s"; step      # lines painted twice where two regions meet
mkdir "$W/_s"; run holes $P holefill.py "$W" "$W/_s"; mv "$W/_s/holefill.json" "$W/../holefill.json"; step
if [ "${GROUND:-0}" = 1 ]; then
  for f in "$W"/*scenery.kn5; do mkdir "$W/_s"; run ground $P groundmerge.py "$W/_s/$(basename "$f")" "$f"; step; done
fi
if [ "${SPOTS:-1}" = 1 ]; then run spots $P -W ignore spots.py on "$W"; fi      # hill climbs, 402 m, drift and meeting places (plain layouts, no script); spots.py off takes them out
if [ "${RAIN:-1}" = 1 ]; then $P rainfx.py on "$W"; fi      # wet roads in the rain: CSP settings only, no script
$P teleport.py off "$W"
if [ "${TELEPORT:-0}" = 1 ]; then $P teleport.py on "$W"; fi
run snap $P snap_lines.py "$W" "$W"
run snapcheck $P snap_lines.py "$W" --check
date > "$W/../finish_v100.done"
