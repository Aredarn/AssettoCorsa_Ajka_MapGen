import json
f='cache_shared/dual_clear.json'; D=json.load(open(f,encoding='utf8')); assert len(D)==1
D.append(dict(corridor=1,s=4184.0,dz=3.9,r=340.0,why="v102: the ring's (dual_ring.json R1) two bridges at (33441, 137) over 8229 (857518526, 1011735613). The 25 m LiDAR model has the cutting there: "
 "line 107.7, 8229 at 104.7 = 3.0 m. Street View, only as a check: 8 on the bridge 259 m, 8229 252-253 m, 150 m before / after the bridge 261 / 256 m (elsewhere on the ring its "
 "figures lie 2.2 m over the line: the camera), so 111.6 on the bridge. v101 had 111.4."))
json.dump(D,open(f,'w',encoding='utf8'),indent=1,ensure_ascii=False)
f='bridges_auto.py'; s=open(f,encoding='utf8').read()
a='''                        d["ids"], zz - zu, CLEAR_ROAD + THICK))
            continue
'''
b='''                        d["ids"], zz - zu, CLEAR_ROAD + THICK))
            Pk = np.asarray(d["P"], float)             # (v102: ... or any other road: Veszprem's ring over 8229 had 3 m)
            Lk = _arc(Pk)
            for n, w in enumerate(ways):
                if (wbb[n][0] > Pk.max(0)).any() or (wbb[n][1] < Pk.min(0)).any() or w["cls"] == "cycleway":
                    continue
                for i, t, j, u in _segx(Pk, np.asarray(w["P"], float), -1e-6):
                    zz = float(np.interp(Lk[i] + t * (Lk[i + 1] - Lk[i]), Lk, d["z_fixed"]))
                    zu = zb[off[n] + j] * (1 - u) + zb[off[n] + j + 1] * u
                    log("bridge %s (dual) over %s way %s: %.2f m over it%s" % (d["ids"], w["cls"], w["id"], zz - zu,
                        "" if zz - zu > CLEAR_ROAD + THICK - 0.3 else " - TOO LOW, a deck needs %.2f (cache_shared/dual_clear.json)" % (CLEAR_ROAD + THICK)))
            continue
'''
assert s.count(a)==1; open(f,'w',encoding='utf8',newline='\n').write(s.replace(a,b))
