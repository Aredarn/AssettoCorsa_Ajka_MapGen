p = "bridges/v101/chain.sh"
s = open(p, encoding="utf-8").read()
old = 'say "OK: built in $W, not installed"; echo "OK $(date \'+%F %T\')" > $V/chain.done'
new = '''if [ ! -f $V/ok_share ]; then      # v101 point 9: one copy of each texture for the whole map (last: the checks above read each kn5's own)
  game; bash run_heavy.sh kn5share $P -X utf8 $V/kn5share.py $W > $V/share.txt 2>&1 || stop "kn5share, see $V/share.txt"
  grep -q "MB -> " $V/share.txt || stop "kn5share, see $V/share.txt"
  game; bash run_heavy.sh kn5stat $P -X utf8 $V/kn5stat.py $V/kn5stat_v101.json $(ls $W/*scenery.kn5 $W/far_*.kn5) > $V/kn5stat_v101.txt 2>&1
  say "$(tail -1 $V/share.txt)"; date > $V/ok_share
fi
''' + old
assert s.count(old) == 1
s = s.replace(old, new)
s = s.replace("# v101, the whole build: ajka -> ajka_ext -> bakony2 -> papa -> veszprem -> merge -> patches -> finish -> far land -> checks.",
              "# v101, the whole build: ajka -> ajka_ext -> bakony2 -> papa -> veszprem -> merge -> patches -> finish -> far land -> checks -> shared textures.")
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
