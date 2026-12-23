p='bridges/v103/spots2.sh'; s=open(p,encoding='utf8').read()
a='mv -f $W/_off.tmp $W/$k && mv -f $X/_t.tmp $X/$k'; assert s.count(a)==1; s=s.replace(a,'mvr $W/_off.tmp $W/$k && mvr $X/_t.tmp $X/$k')
a='stop() {'; assert s.count(a)==1; s=s.replace(a,'mvr() { for z in $(seq 1 60); do mv -f "$1" "$2" 2>/dev/null && return 0; sleep 10; done; return 1; }      # (another check may be reading the file)\nstop() {')
open(p,'w',encoding='utf8',newline='\n').write(s)
