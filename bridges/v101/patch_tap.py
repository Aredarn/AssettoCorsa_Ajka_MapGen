s = open("dual.py", encoding="utf-8").read()
a = '''        tap = ok & (gap > 0.7) & (paved | taper)
'''
assert s.count(a) == 1
s = s.replace(a, '''        # (a wide grass median that only changes its width, as at Marko, keeps the W-beam: the driver, v100 point 1)
        tap = ok & (gap > 0.7) & (paved | (taper & (gap < 3.0)))
''')
open("dual.py", "w", encoding="utf-8").write(s); print("ok")
