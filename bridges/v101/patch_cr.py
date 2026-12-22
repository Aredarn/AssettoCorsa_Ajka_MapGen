f="bridges/v101/chain_rest.sh"; s=open(f,encoding="utf-8").read()
i=s.index("for r in ajka ajka_ext"); j=s.index("if [ ! -f $V/ok_share ]")
s=s[:i]+'''if [ ! -f $V/ok_off ]; then
  mkdir -p out_merged/v101_before_off; for r in ajka ajka_ext bakony2 papa veszprem; do k=${N[$r]}_scenery.kn5; [ -f out_merged/v101_before_off/$k ] || ln $W/$k out_merged/v101_before_off/$k || stop "copy of $k"; done      # (the files as built)
  for r in ajka bakony2 papa veszprem; do
    [ -f $V/ok_off_$r ] && continue; k=$W/${N[$r]}_scenery.kn5
    chk offroad 5000 $P -X utf8 $V/offroad.py $W/_off.tmp $k $V/tri_$r.npz $V/offroad_spots.json $r > $V/offroad_$r.txt 2>&1 && [ -s $W/_off.tmp ] || stop "offroad $r, see $V/offroad_$r.txt"
    mv -f $W/_off.tmp $k || stop "offroad $r move"; say "$(grep 'off the road' $V/offroad_$r.txt)"; date > $V/ok_off_$r
  done
  mkdir -p $W/_far; chk farcut 6500 $P -X utf8 $V/farcut.py $W/_far $W > $V/farcut.txt 2>&1 || stop "farcut, see $V/farcut.txt"
  for f in $W/_far/*scenery.kn5; do [ -e $f ] && { mv -f $f $W/$(basename $f) || stop "farcut move"; }; done; rmdir $W/_far; say "$(grep 'far triangles cut' $V/farcut.txt | tr '\\n' ' ')"; date > $V/ok_off
fi
for r in ajka_ext veszprem papa bakony2 ajka; do
  [ -f $V/ok_on2_$r ] && continue; [ -f $V/check_onroad_${r}_before.txt ] || cp $V/check_onroad_$r.txt $V/check_onroad_${r}_before.txt; ref=""; [ -f out_$r/onroad_ref.npz ] && ref="--ref out_$r/onroad_ref.npz"
  chk onroad_$r 5000 $P -X utf8 $V/onroad.py $V/check_onroad_$r.txt $ref $W/${N[$r]}_scenery.kn5 > $V/check_onroad_$r.log 2>&1
  grep -q '^ON ROAD' $V/check_onroad_$r.log || stop "onroad $r did not run"; say "check onroad $r after: $(grep '^ON ROAD' $V/check_onroad_$r.log) $(grep '  ground:' $V/check_onroad_$r.log | sed 's/.*ground:/ground:/')"; date > $V/ok_on2_$r
done
'''+s[j:]
open(f,"w",encoding="utf-8",newline="\n").write(s)
