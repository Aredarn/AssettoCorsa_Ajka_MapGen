import ast
f="dual.py"; s=open(f,encoding="utf-8").read()
a='''        near &= ~paved & ~tap
        k = 0
'''
b='''        near &= ~paved & ~tap
        if TC.T.get("main_roads"):                             # v102: at a crossing the rail ends 10 m before it, not at the edge of the lane
            k = 0
            while k < len(s):
                if near[k]:
                    k += 1
                    continue
                j = k
                while j + 1 < len(s) and not near[j + 1]:
                    j += 1
                if k > 0 and j + 1 < len(s) and 2 <= j - k + 1 <= 15 and paved[k:j + 1].sum() >= 2:
                    near[max(k - 3, 0):k] = False
                    near[j + 1:j + 4] = False
                    j += 3
                k = j + 1
        k = 0
'''
assert s.count(a)==1; s=s.replace(a,b)
print([l for l in s.splitlines() if l.startswith(("import","from"))])
if "import trackcfg as TC" not in s: s=s.replace("import numpy as np\n","import numpy as np\n\nimport trackcfg as TC\n",1)
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
