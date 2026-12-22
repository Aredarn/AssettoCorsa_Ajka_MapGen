f="city.py"; s=open(f,encoding="utf8").read()
old='''    F = [[0, 1 + (k + 1) % sides, 1 + k] for k in range(sides)]
    if np.dot(np.cross(np.array(V[1]) - V[0], np.array(V[2]) - V[0]), n3) < 0:
        F = [[f_[0], f_[2], f_[1]] for f_ in F]
'''
new='''    F = [[0, 1 + k, 1 + (k + 1) % sides] for k in range(sides)]        # (s1 x s2 = n: counter-clockwise seen from n)
'''
assert s.count(old)==1; s=s.replace(old,new); s=s.replace('''    n3 = np.array([n[0], n[1], 0.0])
    s1 = np.array([-n[1], n[0], 0.0])''','''    s1 = np.array([-n[1], n[0], 0.0])''')
open(f,"w",encoding="utf8").write(s); print("ok")
