f="bridges/v102/chain.sh"; s=open(f,encoding="utf-8").read()
a='CHK ovl 5000 $P'
b='''CHK steep 5000 $P -X utf8 -W ignore $V/steep.py $W/$K all $V1/$K > $V/check_steep.txt 2>&1; say "sudden drops: $(head -1 $V/check_steep.txt)"
for q in $V1 $W; do CHK signcheck 5000 $P -X utf8 $V/signcheck.py $q/$K > $V/check_signs_$(basename $q).txt 2>&1; say "signs: $(head -1 $V/check_signs_$(basename $q).txt | cut -c1-220)"; done
'''
assert s.count(a)==1; s=s.replace(a,b+a); open(f,"w",encoding="utf-8",newline="\n").write(s)
