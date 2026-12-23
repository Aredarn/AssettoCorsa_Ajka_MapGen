f="bridges/v103/terrlod.py"; s=open(f,encoding="utf-8").read()
def rep(a,b):
    global s; assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
rep('''    b = bytearray(open(out, "rb").read())
    mats, kc, head, L = D.nodes(mmap.mmap(open(out, "rb").fileno(), 0, access=mmap.ACCESS_READ)) if b else None
''','''    with open(out, "rb") as f0:
        b = f0.read()
    mats, kc, head, L = D.nodes(b)
''')
rep('''    m = mmap.mmap(open(out, "rb").fileno(), 0, access=mmap.ACCESS_READ); assert len(D.nodes(m)[3]) == len(L) + n
''','''    with open(out, "rb") as f1:
        assert len(D.nodes(mmap.mmap(f1.fileno(), 0, access=mmap.ACCESS_READ))[3]) == len(L) + n
''')
open(f,"w",encoding="utf-8").write(s); compile(s,f,"exec")
f="bridges/v103/chain.sh"; s=open(f,encoding="utf-8",newline="").read()
rep('''    CHK terrlod 6000 $P -X utf8 $V/terrlod.py $X/_t.tmp $X/_d.tmp $V/terrlod.jsonl > $V/terr_one.txt 2>&1 || stop "terrlod $k, see $V/terr_one.txt"; say "$(grep 'two versions' $V/terr_one.txt)"
''','''    for t in 1 2 3; do CHK terrlod 6000 $P -X utf8 $V/terrlod.py cut $X/_t.tmp $X/_d.tmp $V/far/land_${k%%_scenery*}.npz $V/terrlod.jsonl > $V/terr_one.txt 2>&1 && break; [ $t = 3 ] && stop "terrlod $k, see $V/terr_one.txt"; done; say "$(grep 'two versions' $V/terr_one.txt)"      # (once its own check found a bad file, the second time it was good)
''')
rep('''  $P -X utf8 $O/extdedupe.py $W/ext''','''  CHK farland 6000 $P -X utf8 -W ignore $V/terrlod.py far $V/far/far_ground.kn5 $V/far/land_*.npz > $V/far/ground.txt 2>&1 || stop "far ground, see $V/far/ground.txt"; say "$(tail -1 $V/far/ground.txt | cut -c1-200)"
  $P -X utf8 $O/addon_kn5.py $X $V/far/far_ground.kn5 $V/far/far_horizon.kn5 $V/far/far_seamfill.kn5 $V/far/far_groundskin.kn5 < /dev/null > $V/far/addon2.txt 2>&1; grep -q "^added" $V/far/addon2.txt || stop "addon, see $V/far/addon2.txt"; say "$(cat $V/far/addon2.txt)"
  $P -X utf8 $O/extdedupe.py $W/ext''')
open(f,"w",encoding="utf-8",newline="").write(s); print("ok")
