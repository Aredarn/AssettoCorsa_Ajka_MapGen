"""mkhole.py: bridges/v102/holefill_r.py = holefill.py for one region: only the tiles where that region has roads, patches only into its own kn5
   holefill_r.py <kn5 dir> <out dir> <part of the kn5's name>"""
s=open("holefill.py",encoding="utf-8").read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a); s=s.replace(a,b)
r('''H = os.path.dirname(os.path.abspath(__file__))''','''H = "G:/SteamLibrary/steamapps/common/Blender/bakony_ac"; REG = sys.argv[3]''')
r('''            if rd:
                V = kn5r.xyz(A)''','''            if rd and REG in os.path.basename(f):
                V = kn5r.xyz(A)''')
r('''    for ff in sorted({k[0] for k in P}):
''','''    for ff in sorted({k[0] for k in P}):
        if REG not in os.path.basename(files[ff]):
            print("left alone (another region's):", os.path.basename(files[ff]), sum(len(v) for k, v in P.items() if k[0] == ff)); continue
''')
r('''    main(sys.argv[1], sys.argv[2], tuple(float(v) for v in sys.argv[3:6]) if len(sys.argv) > 5 else None)''','''    main(sys.argv[1], sys.argv[2])''')
open("bridges/v102/holefill_r.py","w",encoding="utf-8",newline="\n").write(s); print("ok")
