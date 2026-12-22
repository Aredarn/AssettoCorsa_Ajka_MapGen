s=open("bridges/v101/drawstep.sh",encoding="utf-8").read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:80]); s=s.replace(a,b)
r('''game() { while tasklist 2>/dev/null | grep -qi "acs.exe"; do sleep 30; done; }
heavy() { game; bash run_heavy.sh "$@"; }
''','''. $V/wait_game.sh                                   # (game, chk: no game running, room in the RAM, the memory guard; 2026-12-22)
heavy() { local l=$1; shift; chk $l 6000 "$@"; }
''')
r("bash run_heavy.sh drawview ../blender.exe","bash run_heavy.sh drawview $P $V/guarded.py --most 10000 --log $V/guard_checks.log -- ../blender.exe",2)
r("$P -X utf8 $V/cpuload.py","game; $P -X utf8 $V/cpuload.py",2)
r("  t=$($P -X utf8 $V/drawcmp.py","  grep -q '^ON ROAD' $C/onroad_$r.log || odd \"onroad $r did not run\"; t=$($P -X utf8 $V/drawcmp.py")
r("2>&1 | grep \"^check\" > $C/spots_$t.txt","2>/dev/null | grep \"^check\" > $C/spots_$t.txt")
r("2>&1 | grep -v \"heavy\" > $C/snap_$t.txt","2>/dev/null | grep -v \"heavy\" > $C/snap_$t.txt")
open("bridges/v101/drawstep.sh","w",encoding="utf-8",newline="\n").write(s)
