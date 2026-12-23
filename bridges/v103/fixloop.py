p='mainroads.py'; s=open(p,encoding='utf8').read()
a="def heights(S, mask, z, zfun, near_loop, hw, planes=(), rail=None, log=print):"
assert s.count(a)==1; s=s.replace(a,"def heights(S, mask, z, zfun, near_loop, hw, planes=(), rail=None, log=print, blend=32.0):")
a="""            d = d + dz
            if np.abs(dz).max() > 0.5:"""
assert s.count(a)==1; s=s.replace(a,"""            # (zfun is the loop road's own height at the loop, the ground's from `blend` m beside it: the loop has its photo heights in it already.
            # Counted twice there, road 82's other carriageway stood 2 m high as a heap of asphalt at the end of the loop's bridge, (32884,-151))
            tl = np.clip((np.asarray(near_loop(G)[1], float) - hw) / blend, 0.0, 1.0)
            dz = dz * tl * tl * (3.0 - 2.0 * tl)
            d = d + dz
            if np.abs(dz).max() > 0.5:""")
open(p,'w',encoding='utf8',newline='').write(s)
p='build_track.py'; s=open(p,encoding='utf8',newline='').read()
a="hw, planes=planes_, rail=det_prep.get(\"railway\"), log=log)\n                    a_ = 0"
b=a.replace('\n','\r\n'); k=a if s.count(a)==1 else b; assert s.count(k)==1,(s.count(a),s.count(b))
s=s.replace(k,k.replace("log=log)","log=log, blend=BLEND_DIST)")); open(p,'w',encoding='utf8',newline='').write(s)
