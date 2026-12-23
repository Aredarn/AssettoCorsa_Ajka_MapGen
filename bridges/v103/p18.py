f="bridges/v103/chain.sh"; s=open(f,encoding="utf-8",newline="").read()
a='''CHK built 5000 $P'''; assert s.count(a)==1
s=s.replace(a,'''for q in $KN; do k=$(kn $q); r=${q%%:*}; CHK side 5000 $P -X utf8 -W ignore $V/side.py $r $W/$k $OLD/$k "-60000,-60000,90000,90000" > $V/check_side_$r.txt 2>&1; say "side streets at raised roads, $r: $(grep -c steepest $V/check_side_$r.txt) steeper than 12 %, $(head -2 $V/check_side_$r.txt | tail -1 | cut -c1-120)"; done
CHK built 5000 $P''')
s=s.replace('all $W) > $V/check_built.txt','all $W) > $V/check_built.txt')
open(f,"w",encoding="utf-8",newline="").write(s)
f="bridges/v103/LISTA.md"; s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
k="## B2. Performance list"; assert s.count(k)==1
s=s.replace(k,'''- 2026-12-22 21:00, from section-builder: road 71 in Balatonfured (30104, -16520), the two one-way lines had heights 0.54 m apart, a ridge down the middle. FIXED in mainroads.py (_twins), tried without a build: 0.02 m apart; also acts on 14 km of twin lanes round Veszprem.
- 2026-12-22 21:00, narrow strips of ground between two regions keep no far version (terrlod.py): drawn at any distance as before.
- 2026-12-22 21:00, the ground model has no data north of the county: road heights are not corrected there (82 north of Bakonyszentkiraly).

'''.replace("\n",nl)+k)
open(f,"w",encoding="utf-8",newline="").write(s); print("ok")
