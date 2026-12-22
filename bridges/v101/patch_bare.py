s = open("build_track.py", encoding="utf-8").read()
a = '''            tcls[(slope > 9.0) & ((tcls >= 4) | (tcls == 2)) & (raw_c != landuse.BARE) &
                 (np.hypot(cen[:, 0] - dx_, cen[:, 1] - dy_) < dr_ + 45.0)] = 0
'''
assert s.count(a) == 1
s = s.replace(a, '''            tcls[(slope > 9.0) & ((tcls >= 4) | (tcls == 2)) &
                 (np.hypot(cen[:, 0] - dx_, cen[:, 1] - dy_) < dr_ + 45.0)] = 0
''')
open("build_track.py", "w", encoding="utf-8").write(s); print("ok")
