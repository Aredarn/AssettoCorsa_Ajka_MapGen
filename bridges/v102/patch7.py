import ast
f="mainroads.py"; s=open(f,encoding="utf-8").read()
a="                if run and a - run[-1][1] < 70.0:\n"; assert s.count(a)==1
s=s.replace(a,"                if run and a - run[-1][1] < 130.0:              # (closer than that the ramps leave a notch: one lane right through)\n")
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
