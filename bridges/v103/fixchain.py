p='bridges/v103/chain.sh'; s=open(p,encoding='utf-8',newline='').read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a); s=s.replace(a,b)
r("  if [ ! -f $V/ok_merge ]; then\n    [ -e $W ]","  if [ ! -f $V/ok_rim ]; then\n    [ -e $W ]")
r("    for f in $(all $W); do [ \"$(stat -c %h $f)\" = 1 ] || { cp $f $W/_c.tmp && mv -f $W/_c.tmp $f || stop \"copy $f\"; }; done\n    set -- $(all $W); a=$1; e=$2; b=$3; p=$4; v=$5\n",
  "    for f in $(all $W); do [ \"$(stat -c %h $f)\" = 1 ] || { cp $f $W/_c.tmp && mv -f $W/_c.tmp $f || stop \"copy $f\"; }; done\n")
r("  if [ ! -f $V/ok_rim ]; then\n","  set -- $(all $W); a=$1; e=$2; b=$3; p=$4; v=$5\n  if [ ! -f $V/ok_rim ]; then\n    rm -f $V/ok_pat_*\n")
r("    pat() { o=$1; shift; CHK patch 6500 ","    date > $V/ok_rim\n  fi\n  if [ ! -f $V/ok_merge ]; then\n    pat() { o=$1; shift; m=$V/ok_pat_$(basename $o .kn5); [ -f $m ] && return; CHK patch 7000 ")
r("[ ! -f $W/_patch.tmp ] || mv -f $W/_patch.tmp $o; }","[ ! -f $W/_patch.tmp ] || mv -f $W/_patch.tmp $o; date > $m; }")
r("    : > $V/patch_lm.txt; say \"holes at the borders\"","    say \"holes at the borders\"")
open(p,'w',encoding='utf-8',newline='').write(s)
