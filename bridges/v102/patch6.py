import ast
f="mainroads.py"; s=open(f,encoding="utf-8").read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a); s=s.replace(a,b)
r('''        for Q in over:
            if ((Q.min(0)''','''        for Q in over:
            if np.hypot(*(P - Q[0]).T).min() < 4.0 and np.hypot(*(P - Q[-1]).T).min() < 4.0:
                continue                                      # (this road's own deck: what lies under it is no reason to keep the valley)
            if ((Q.min(0)''')
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
