s = open("build_track.py", encoding="utf-8").read()
old = '''        zb[bi_] = np.minimum(zb_new_, zr[bi_ % N] - 1.15 - 0.4)
'''
new = '''        zb_deck_ = (bi_, np.minimum(zb_new_, zr[bi_ % N] - 1.15 - 0.4))       # (set on zb before the triangulation)
'''
assert s.count(old) == 1
s = s.replace(old, new)
old = '''        allp = np.vstack([bnd, pts])
        allz = np.r_[zb, zp]'''
new = '''        allp = np.vstack([bnd, pts])
        if loop_deck.any():
            zb[zb_deck_[0]] = zb_deck_[1]                 # (v101: a loop deck span's edges: the ground under it)
        allz = np.r_[zb, zp]'''
assert s.count(old) == 1
s = s.replace(old, new)
open("build_track.py", "w", encoding="utf-8").write(s)
print("ok")
