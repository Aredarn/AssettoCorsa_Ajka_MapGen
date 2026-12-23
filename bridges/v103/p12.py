f="bridges/v103/chain.sh"; s=open(f,encoding="utf-8",newline="").read()
a=s.index("    # the horizon of v101 stays"); b=s.index("date > $V/ok_far\n",a)
s=s[:a]+'''say "land beyond the edge, new (Veszprem grew)"; CHK cover 6500 $P -X utf8 $O/cover.py $W $V/far/cov103 > $V/far/cover.txt 2>&1 || stop "cover, see $V/far/cover.txt"
    CHK horizon 6500 $P -X utf8 $O/horizon.py $V/far/cov103.npz $V/far/far_horizon.kn5 15 > $V/far/horizon.txt 2>&1 || stop "horizon, see $V/far/horizon.txt"; [ -s $V/far/far_horizon.kn5 ] || stop "far_horizon.kn5"; '''+s[b:]
s=s.replace('    mkdir -p $V/far; say "slits between','    mkdir -p $V/far; say "slits between',1)
open(f,"w",encoding="utf-8",newline="").write(s)
