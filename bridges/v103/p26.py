def edit(f,pairs):
    s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
    for a,b in pairs:
        a,b=a.replace("\n",nl),b.replace("\n",nl); assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
edit("streets.py",[('''        z = np.minimum(np.maximum(zs + kerb, zg + 0.03), zg + 0.2)      # (v101: not on a hump above the verge)
''','''        # v103: over a smoothed upper line of the ground, not its every bump: the paths looked like a washboard (Veszprem, by the arena)
        zg = np.max([np.pad(zg, 3, mode="edge")[k_:k_ + len(zg)] for k_ in range(7)], axis=0)
        zg = np.convolve(np.pad(zg, 6, mode="edge"), ker, "valid")
        z = np.minimum(np.maximum(zs + kerb, zg + 0.03), zg + 0.2)      # (v101: not on a hump above the verge)
        z = np.convolve(np.pad(z, 6, mode="edge"), ker, "valid")
'''),
('''                for pt in (A_[jj], B_[jj]):                          # skirt down to the ground
                    V.append((pt[0], pt[1], z[jj] - kerb - 0.25))
                    UV.append((0.0, s[jj] / 2.0))
            # top: 0,1 (j) 4,5 (j+1); skirts: 2,3 (j) 6,7 (j+1)
            F += [(b0, b0 + 1, b0 + 5), (b0, b0 + 5, b0 + 4)]
            for f_ in ((b0, b0 + 4, b0 + 6), (b0, b0 + 6, b0 + 2), (b0 + 1, b0 + 3, b0 + 7), (b0 + 1, b0 + 7, b0 + 5)):
                F += [f_, (f_[0], f_[2], f_[1])]                   # the kerb faces: both sides
''','''                for pt in (A_[jj], B_[jj]):                          # skirt down to the ground
                    V.append((pt[0], pt[1], z[jj] - kerb - 0.25))
                    UV.append((0.0, s[jj] / 2.0))
                for pt in (A_[jj], B_[jj]):                          # (its upper edge has points of its own: the surface is not shaded round the corner)
                    V.append((pt[0], pt[1], z[jj]))
                    UV.append((0.0, s[jj] / 2.0 + 0.1))
            # top: 0,1 (j) 6,7 (j+1); skirts: 2,3 (j) 8,9 (j+1) below, 4,5 (j) 10,11 (j+1) above
            F += [(b0, b0 + 1, b0 + 7), (b0, b0 + 7, b0 + 6)]
            for f_ in ((b0 + 4, b0 + 10, b0 + 8), (b0 + 4, b0 + 8, b0 + 2), (b0 + 5, b0 + 3, b0 + 9), (b0 + 5, b0 + 9, b0 + 11)):
                F += [f_, (f_[0], f_[2], f_[1])]                   # the kerb faces: both sides
''')])
