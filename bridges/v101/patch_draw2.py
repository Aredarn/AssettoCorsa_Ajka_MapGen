import ast
def rep(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:90]); s = s.replace(a, b)
    ast.parse(s); open(f, "w", encoding="utf-8", newline="\n").write(s); print("ok", f)
rep("bridges/v101/plan_merge.py", [('''def group_lod(H, g, c):
    """lodOut of the joined mesh round centre c: whoever is within a member's distance is within this one's"""
    if (H[g, 10] <= 0).any():
        return 0.0
    return float((np.sqrt(((H[g][:, 11:14] - c) ** 2).sum(1)) + H[g, 10]).max())''', '''def group_lod(H, g, c, r):
    """lodOut of the joined mesh (centre c, radius r): whoever is within a member's distance is within this one's, whether the
    game measures to the middle of a mesh or to the edge of its sphere"""
    if (H[g, 10] <= 0).any():
        return 0.0
    return float((np.sqrt(((H[g][:, 11:14] - c) ** 2).sum(1)) + H[g, 10] + np.maximum(H[g, 14] - r, 0.0)).max()) + 0.01''')])
rep("bridges/v101/drawmerge.py", [("            lod = P.group_lod(H, g, c.astype(float))\n", '''            lod = P.group_lod(H, g, c.astype(float), r)
            if lod > 0:                                       # (proof that nothing goes earlier than before: metres to spare)
                q = np.sqrt(((H[g][:, 11:14] - c) ** 2).sum(1)) + H[g, 10]
                spare = min(spare, float((np.float32(lod) - q).min()), float((np.float32(lod) + r - q - H[g, 14]).min()))
'''), ("    gone, mark = set(), set()\n", "    gone, mark = set(), set()\n    spare = 1e9\n"),
 ("    bad = [k for k in set(D1)", '''    if spare < 0:
        sys.exit("STOP: %s: something would vanish %.2f m earlier than before" % (src, -spare))
    bad = [k for k in set(D1)''')])
rep("bridges/v101/mergesim3.py", [("P.group_lod(H,ix,c),H[ix,6].sum()", "P.group_lod(H,ix,c,Rr),H[ix,6].sum()"), ("P.group_lod(H,ix,c),6,0)", "P.group_lod(H,ix,c,Rr),6,0)")])
rep("bridges/v101/view2.py", [('''        d=np.hypot(Q[:,0]-bs[0],Q[:,1]+bs[2]).min()-bs[3]
''', '''        if LODP is not None and lod[1]>0 and np.linalg.norm(np.array([bs[0],-bs[2],bs[1]])-LODP)>lod[1]: continue      # (as the game: gone past its draw distance)
        d=np.hypot(Q[:,0]-bs[0],Q[:,1]+bs[2]).min()-bs[3]
'''), ("import glob\nPOOL={}", "import glob\nLODP=np.array(json.load(open(os.environ['CAMS']))[os.environ['LODCAM']][0]) if os.environ.get('LODCAM') else None\nPOOL={}")])
