import ast
f="mainroads.py"; s=open(f,encoding="utf-8").read()
a='''        zi = np.interp(s, g, x)
        put = ~mask[ix]
'''
b='''        if os.environ.get("MR_DUMP"):                        # (the inputs of every line, for tuning offline)
            import pickle
            with open(os.environ["MR_DUMP"], "ab") as f_:
                pickle.dump(dict(ids=[(ways[n]["id"], r) for n, r in seq], G=G, g=g, d=d, br=br, hit=hit, top=top, fx=fx, fz=fz, x=x, keepout=keepout), f_)
        zi = np.interp(s, g, x)
        put = ~mask[ix]
'''
assert s.count(a)==1; s=s.replace(a,b).replace("import math\n\nimport numpy","import math\nimport os\n\nimport numpy",1)
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
