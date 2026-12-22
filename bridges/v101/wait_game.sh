# source this: game() waits while a game runs (Assetto Corsa, AC EVO, ACC: 2026-12-22 EVO alone took 14 GB) and until there is room in the RAM.  game [MB free wanted, 5000]
game() {
  local want=${1:-5000} n=0 f
  while :; do
    if tasklist 2>/dev/null | grep -qiE "acs\.exe|acs_x86|AssettoCorsa|acc\.exe|AC2-Win64"; then n=0; sleep 30; continue; fi
    f=$(powershell -NoProfile -Command "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)" < /dev/null | tr -dc 0-9)
    [ "${f:-0}" -ge "$want" ] && { n=$((n+1)); [ $n -ge 2 ] && return; sleep 5; continue; }      # (twice in a row: not between two starts of a game)
    n=0; sleep 30
  done
}
# chk <label> <most MB> <command...>: one check or merge step, under the lock and the memory guard; stopped by the guard (99): waits for room and tries twice more
chk() {
  local l=$1 m=$2 t rc; shift 2
  for t in 1 2 3; do
    game; bash run_heavy.sh $l ../5.3/python/bin/python.exe bridges/v101/guarded.py --most $m --log bridges/v101/guard_checks.log -- "$@"; rc=$?
    [ $rc = 99 ] || return $rc; sleep 60
  done; return 99
}
