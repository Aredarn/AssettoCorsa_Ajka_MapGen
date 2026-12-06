#!/usr/bin/env bash
# Run ONE heavy job at a time (Blender build, render batch, big analysis).
# Usage:  bash run_heavy.sh <label> <command> [args...]
# Waits until no other heavy job holds the lock, then runs the command.
# Reason: the PC has 16 GB RAM; a build (~20 M triangles) plus a render or
# an analysis at the same time runs it out of memory and freezes it.
set -u
LOCK="$(dirname "$0")/out_ajka/heavy.lock"
label="$1"; shift
while ! mkdir "$LOCK" 2>/dev/null; do
  holder=$(cat "$LOCK/info" 2>/dev/null)
  pid=${holder%% *}
  # stale lock: holder process is gone
  if [ -n "$pid" ] && ! kill -0 "$pid" 2>/dev/null; then
    echo "[heavy] removing stale lock ($holder)"; rm -rf "$LOCK"; continue
  fi
  echo "[heavy] '$label' waiting; busy: $holder"; sleep 60
done
echo "$$ $label $(date '+%F %T')" > "$LOCK/info"
trap 'rm -rf "$LOCK"' EXIT INT TERM
echo "[heavy] start '$label'"
"$@"
rc=$?
echo "[heavy] done '$label' (exit $rc)"
exit $rc
