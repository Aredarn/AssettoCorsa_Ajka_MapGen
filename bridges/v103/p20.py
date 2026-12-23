def edit(f,pairs):
    s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
    for a,b in pairs:
        a,b=a.replace("\n",nl),b.replace("\n",nl); assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
edit("build_track.py",[('''extra_trees.append((float(x_), float(y_), float(np.clip(h_ / 15.0, 0.4, 1.35))))''','''extra_trees.append((float(x_), float(y_), -float(np.clip(h_, 5.0, 32.0)) if TC.T.get("tree_heights", TC.T.get("main_roads")) else float(np.clip(h_ / 15.0, 0.4, 1.35))))'''),
('''extra_trees.append((float(x_), float(y_), float(np.clip(hh_ / 15.0, 0.4, 1.3))))''','''extra_trees.append((float(x_), float(y_), -float(np.clip(hh_, 5.0, 32.0)) if TC.T.get("tree_heights", TC.T.get("main_roads")) else float(np.clip(hh_ / 15.0, 0.4, 1.3))))'''),
('''        spr_h = np.array([sprites[skeys[i]]["height"] for i in vidx])
        spr_w = np.array([sprites[skeys[i]]["width"] for i in vidx])
        squeeze_t''','''        spr_h = np.array([sprites[skeys[i]]["height"] for i in vidx])
        spr_w = np.array([sprites[skeys[i]]["width"] for i in vidx])
        # v103 (found by the Balaton map's builder): a tree measured on the photo comes as minus its height in metres; the pictures are 17-27 m tall, not 15,
        # these trees stood 1.67 times too tall
        mt_ = sc_t < 0
        sc_t[mt_] = -sc_t[mt_] / spr_h[mt_]
        if mt_.any():
            log("trees: %d at the height measured on the photo, median %.1f m" % (int(mt_.sum()), float(np.median((sc_t * spr_h)[mt_]))))
        squeeze_t''')])
