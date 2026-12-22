s = open("build_track.py", encoding="utf-8").read()
old = '''        bq_, bd_ = near_ground_(bnd[bi_], np.r_[np.nonzero(loop_deck)[0], np.nonzero(loop_deck)[0]], np.zeros(len(bi_)))
'''
assert s.count(old) == 1
s = s.replace(old, "")
open("build_track.py", "w", encoding="utf-8").write(s)
print("ok")
