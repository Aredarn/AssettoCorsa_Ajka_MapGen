f="streets.py"; s=open(f,encoding="utf-8",newline="").read(); a=s.index("def side_paths("); b=s.index("def underpass_pins("); t=s[a:b]
assert t.count("s[jj] / 2.0")==3,t.count("s[jj] / 2.0"); t=t.replace("s[jj] / 2.0 + 0.1","s[jj] / 8.0 + 0.05").replace("s[jj] / 2.0","s[jj] / 8.0")
k="        V, F, UV = [], [], []\n" if "\r\n" not in s else "        V, F, UV = [], [], []\r\n"; assert t.count(k)==1
t=t.replace(k,"        # v103: det_asphalt's picture is 1 x 4 (2 m wide, 8 m long); laid 2 m long its light and dark patches were stripes across the path"+k[-(2 if k.endswith("\r\n") else 1):]+k)
s=s[:a]+t+s[b:]; compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print("ok")
