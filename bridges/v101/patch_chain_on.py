f = "bridges/v101/chain.sh"; s = open(f, encoding="utf-8").read()
def r(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:80]); s = s.replace(a, b)
r("bridges_auto.py landuse_build.py roundabouts.py; do", "bridges_auto.py landuse_build.py roundabouts.py road_clear.py touge.py bridges/v101/onroad.py; do")
r('''if [ ! -f $V/ok_share ]; then      # v101 point 9''', '''for q in ajka:ajka_devecser ajka_ext:ajka_ext bakony2:bakony_region papa:papa_region veszprem:veszprem_region; do      # kerbs, islands, pavements, poles, signs, barriers on or up to 4.5 m above a carriageway, decks included
  r=${q%%:*}; ref=""; [ -f out_$r/onroad_ref.npz ] && ref="--ref out_$r/onroad_ref.npz"
  game; bash run_heavy.sh onroad_$r $P -X utf8 $V/onroad.py $V/check_onroad_$r.txt $ref $W/${q##*:}_scenery.kn5 > $V/check_onroad_$r.log 2>&1; say "check onroad $r: $(grep '^ON ROAD' $V/check_onroad_$r.log || echo 'did not run, see the log')"
done
if [ ! -f $V/ok_share ]; then      # v101 point 9''')
open(f, "w", encoding="utf-8", newline="\n").write(s)
