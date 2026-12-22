import ast
f="bridges/v101/farcut.py"; s=open(f,encoding="utf-8").read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
r('''            V = np.concatenate([A, np.concatenate(VN)]) if VN else A;''','''            # the cut edges get a wall of the same ground 5 m down: the far ground ends up to some metres above the asphalt, and one saw through under it
            E = collections.defaultdict(list)
            for T in VN:
                for a, b in ((0, 1), (1, 2), (2, 0)): E[tuple(sorted((tuple(np.round(T[a][:3], 2)), tuple(np.round(T[b][:3], 2)))))].append((T[a], T[b]))
            for e in [v[0] for v in E.values() if len(v) == 1]:
                a, b = e; a2, b2 = a.copy(), b.copy(); a2[1] -= 5.0; b2[1] -= 5.0; a2[7] += 1.2; b2[7] += 1.2
                for T in ((a, b, b2), (a, b2, a2), (a, b2, b), (a, a2, b2)): FN.append(np.arange(3) + 3 * len(VN)); VN.append(np.array(T))
                st["walls"] += 1
            V = np.concatenate([A, np.concatenate(VN)]) if VN else A;''')
r('''pieces kept %d, gone %d" % (os.path.basename(f), sum(map(len, M.values())), st["kept"], st["gone"])''','''pieces kept %d, gone %d, walls along the cut %d" % (os.path.basename(f), sum(map(len, M.values())), st["kept"], st["gone"], st["walls"])''')
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
