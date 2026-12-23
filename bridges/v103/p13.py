f="bridges/v103/terrlod.py"; s=open(f,encoding="utf-8").read()
doc_end=s.index('import json, mmap')
s='''"""terrlod.py cut <out.kn5> <in.kn5> <part.npz> [report.json]      then      terrlod.py far <far_ground.kn5> <part.npz>...
the ground in two versions (v103, points 7 and 13).

Every region's ground had no draw distance: from any place the game drew all of it, 17 of the 20-26 million triangles in range, 1500 draw calls. Here ("cut") the
drawn ground of a file goes into cells of 2.4 km, the triangles as they are, drawn up to 1800 m from the cell's edge; a piece that is a collision mesh too stays one
mesh and gets a draw distance that reaches at least as far as its cell's (nothing is stored twice). Beyond that far_ground.kn5 ("far") takes over: one mesh a cell, points about 30 m apart
(12 m near roads), one picture for the whole map with the mean colour of each ground material. A cell's near and far version carry the same bounding sphere, lodOut =
lodIn, so there is never none and never both, whichever way the game measures. The far one reaches one point's distance over the edge and lies 0.6 m lower: no slits.
Shoulders of the road: a draw distance of 3000 m. Everything else, the collision meshes too, stays byte for byte (checked)."""
'''+s[doc_end:]
def rep(a,b):
    global s; assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
rep('''FEW = 60               # a material with fewer far triangles in a piece takes the look of the piece's main one (a draw call each)
''','''PX0, PZ0, PXM, PN = -13000.0, -43000.0, 16.8, 4096       # the picture: its corner in the game's x, z, metres a pixel, pixels
DARK = {"terrain_forest": 0.86, "terrain_canopy": 0.86, "terrain_paving": 1.2}                        # (their ksAmbient / ksDiffuse against the grass's)
''')
rep('def main(out, src, rep=None):','def cut(out, src, part, rep=None):')
rep('''    ckey = np.where(OW >= 0, -1 - OW, ckey)                       # (below zero: a piece of its own)
''','')
a=s.index("    n_near = n_far = t_near = t_far = v_far = 0"); b=s.index("    # check: everything else byte for byte")
s=s[:a]+'''    n_near = n_far = t_near = t_far = v_far = 0
    order = np.argsort(ckey, kind="stable"); cu, cs = np.unique(ckey[order], return_index=True); ce = np.r_[cs[1:], len(order)]
    rows = {int(k): order[a:b] for k, a, b in zip(cu, cs, ce)}
    gt = np.nonzero(good)[0]                                       # cluster -> the good triangles on it (for the rim)
    ct = C[gt].ravel(); co = np.argsort(ct, kind="stable"); ctri = np.repeat(gt, 3)[co]; cstart = np.searchsorted(ct[co], np.arange(len(u) + 1))
    own_lod, FAR = {}, []
    ball = {}
    for k, ix in rows.items():
        g_ = ix[good[ix]]
        t = np.zeros(0, np.int64)
        if len(g_):
            q = np.unique(C[g_]); t = np.unique(np.concatenate([ctri[cstart[w]:cstart[w + 1]] for w in q]))
            T = C[t]; s_ = np.sort(T, axis=1)
            _, w = np.unique((s_[:, 0] * len(u) + s_[:, 1]) * 1.0 * len(u) + s_[:, 2], return_index=True)
            t, T = t[w], T[w]
            p = W[T][:, :, :3].astype(float)
            ny = (p[:, 1, 2] - p[:, 0, 2]) * (p[:, 2, 0] - p[:, 0, 0]) - (p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 2] - p[:, 0, 2])      # up?
            ok = np.abs(ny) > 1.0
            t, T, ny = t[ok], T[ok].copy(), ny[ok]
            T[ny < 0] = T[ny < 0][:, [0, 2, 1]]
        Q = P[np.unique(F[ix])]
        if len(t):
            Q = np.vstack([Q, W[np.unique(T)][:, :3].astype(float)])
        lo, hi = Q.min(0), Q.max(0)
        c = ((lo + hi) / 2).astype(np.float32); r = float(np.linalg.norm((hi - lo) / 2)) * 1.0001 + 0.5; lod = float(np.float32(NEAR + r))
        ball[k] = (c, r, lod)
        for i in np.unique(OW[ix][OW[ix] >= 0]):
            h = L[i][3][2]
            own_lod[int(i)] = max(own_lod.get(int(i), 0.0), lod + float(np.linalg.norm(np.array(h[11:14]) - c)) + max(0.0, r - h[14]) + 1.0)
        if len(t):
            for A, G in pieces(W, T):
                FAR.append((A, G, c, r, lod)); n_far += 1; t_far += len(G); v_far += len(A)
    with open(tmp, "wb") as o:
        a = 0
        def upto(e):
            nonlocal a
            while a < e:
                k = min(e, a + (1 << 24)); o.write(m[a:k]); a = k
        for i, (s, e, nm, d) in enumerate(L):
            if i in gone and nm[:1].isdigit():          # stays, with a draw distance
                upto(e - 21); o.write(struct.pack("<f", own_lod[i])); a = e - 17
            elif i in gone:
                upto(s); a = e
            elif i in sh:
                upto(e - 21); o.write(struct.pack("<f", SHOULDER + d[2][14])); a = e - 17
        upto(len(m))
        kept = sum(1 for i in take if L[i][2][:1].isdigit())
        for k, ix in rows.items():
            c, r, lod = ball[k]
            t_near += len(ix); ix = ix[OW[ix] < 0]
            for mt in np.unique(M[ix]):
                t = ix[M[ix] == mt]
                for A, G in pieces(V, F[t]):
                    write_mesh(o, "TLN_%05d" % n_near, int(CS[t[0]]), int(mt), int(LY[t[0]]), 0.0, lod, c, r, A, G); n_near += 1
        o.seek(kc); o.write(struct.pack("<I", len(L) - (len(take) - kept) + n_near))
    # which material lies where: points of every triangle, about one per 60 m2
    ar = np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1) / 2
    num = np.clip((ar / 60.0).astype(int) + 1, 1, 400); ti = np.repeat(np.arange(len(F)), num); rg = np.random.default_rng(5)
    a1, a2 = rg.random(len(ti)), rg.random(len(ti)); fl = a1 + a2 > 1; a1[fl], a2[fl] = 1 - a1[fl], 1 - a2[fl]
    x = X[F[ti, 0]] + (X[F[ti, 1]] - X[F[ti, 0]]) * a1[:, None] + (X[F[ti, 2]] - X[F[ti, 0]]) * a2[:, None]
    px = np.floor((x - (PX0, PZ0)) / PXM).astype(np.int64)
    assert (px >= 0).all() and (px < PN).all(), "the picture is too small for the map: %s %s" % (x.min(0), x.max(0))
    un, iv = np.unique(M, return_inverse=True)
    kk = px[:, 1] * PN + px[:, 0]; ku, ki = np.unique(kk * len(un) + iv[ti], return_inverse=True); wsum = np.bincount(ki, (ar / num)[ti])
    np.savez(part, A=np.vstack([q[0] for q in FAR]).astype(np.float32), nA=[len(q[0]) for q in FAR], G=np.vstack([q[1] for q in FAR]).astype(np.uint16), nG=[len(q[1]) for q in FAR],
             c=np.array([q[2] for q in FAR]), r=[q[3] for q in FAR], lod=[q[4] for q in FAR], cell=ku // len(un), mat=ku % len(un), w=wsum, names=[mats[q] for q in un])
'''+s[b:]
rep('''"near=[''' if False else '''r_ = dict(file=os.path.basename(src), near=[n_near, int(t_near)]''','''r_ = dict(file=os.path.basename(src), near=[n_near + kept, int(t_near)]''')
rep('''(r_["file"], n_near, t_near / 1e6''','''(r_["file"], n_near + kept, t_near / 1e6''')
rep('''if __name__ == "__main__":
    main(*sys.argv[1:4])
''','''def far(out, *parts):
    """far_ground.kn5: every region's far ground, one material"""
    sys.path[:0] = ["."]
    from PIL import Image
    import kn5_writer as K
    Image.MAX_IMAGE_PIXELS = None
    col, wt = np.zeros((PN * PN, 3)), np.zeros(PN * PN)
    stem = lambda n: {"terrain_paving": "det_concrete"}.get(n, n if n.split("_")[1] not in ("grass", "forest", "rock", "canopy") else n.split("_")[1])      # noqa: E731
    mean = {}
    w = K.KN5Writer("farground")
    N = []
    for p in parts:
        d = np.load(p, allow_pickle=False)
        nm = [str(q) for q in d["names"]]
        for n in nm:
            if n not in mean:
                mean[n] = np.asarray(Image.open("textures/%s_diff.png" % stem(n)).convert("RGB"), float).reshape(-1, 3).mean(0) * DARK.get(n, 1.0)
        cm = np.array([mean[n] for n in nm])
        for q in range(3):
            np.add.at(col[:, q], d["cell"], d["w"] * cm[d["mat"], q])
        np.add.at(wt, d["cell"], d["w"]); N.append(d)
    im = (col / np.maximum(wt, 1e-9)[:, None]).reshape(PN, PN, 3); have = (wt > 0).reshape(PN, PN)
    for _ in range(12):                                # over the edges, so that no black creeps in
        p, h = np.pad(im * have[:, :, None], ((1, 1), (1, 1), (0, 0))), np.pad(have.astype(float), 1)
        s, n = p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:], h[:-2, 1:-1] + h[2:, 1:-1] + h[1:-1, :-2] + h[1:-1, 2:]
        new = ~have & (n > 0); im[new] = s[new] / n[new][:, None]; have |= new
    im[~have] = mean.get("terrain_grass", (90, 100, 60))
    pic = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)); pic.save(out[:-4] + ".png")
    w.add_texture("far_ground.dds", K.make_dds(pic, "DXT1"))
    w.add_material("far_ground", "ksPerPixel", K.PERPIXEL_PROPS(0.26, 0.22), [("txDiffuse", "far_ground.dds")])
    w.write(out)                                       # head and material; the meshes behind it with their own spheres
    b = bytearray(open(out, "rb").read())
    mats, kc, head, L = D.nodes(mmap.mmap(open(out, "rb").fileno(), 0, access=mmap.ACCESS_READ)) if b else None
    n = t = 0
    with open(out + ".tmp", "wb") as o:
        o.write(b)
        for d in N:
            a = np.r_[0, np.cumsum(d["nA"])]; g = np.r_[0, np.cumsum(d["nG"])]
            for q in range(len(d["nA"])):
                A = d["A"][a[q]:a[q + 1]].copy(); G = d["G"][g[q]:g[q + 1]]
                A[:, 6], A[:, 7] = (A[:, 0] - PX0) / (PXM * PN), (A[:, 2] - PZ0) / (PXM * PN)
                A[:, 8:11] = (1, 0, 0)
                write_mesh(o, "FARG_%05d" % n, 0, 0, 0, float(d["lod"][q]), 100000.0, d["c"][q], float(d["r"][q]), A, G); n += 1; t += len(G)
        o.seek(kc); o.write(struct.pack("<I", len(L) + n))
    os.replace(out + ".tmp", out)
    m = mmap.mmap(open(out, "rb").fileno(), 0, access=mmap.ACCESS_READ); assert len(D.nodes(m)[3]) == len(L) + n
    print("%s: %d meshes, %.2f M triangles, %.1f MB, colours: %s" % (os.path.basename(out), n, t / 1e6, os.path.getsize(out) / 1e6, {k: tuple(int(q) for q in v) for k, v in mean.items()}))


if __name__ == "__main__":
    dict(cut=cut, far=far)[sys.argv[1]](*sys.argv[2:])
''')
rep('''    rest = [q for i, q in enumerate(L) if i not in gone or q[2][:1].isdigit()]; rest2 = [q for q in L2 if not q[2].startswith(("TLN_", "TLF_"))]''','''    rest = [q for i, q in enumerate(L) if i not in gone or q[2][:1].isdigit()]; rest2 = [q for q in L2 if not q[2].startswith("TLN_")]''')
open(f,"w",encoding="utf-8").write(s); compile(s,f,"exec"); print("ok")
