def edit(f,pairs):
    s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
    for a,b in pairs:
        a,b=a.replace("\n",nl),b.replace("\n",nl); assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
edit("detail_build.py",[('''            BD.house_wall(A_, sty_, p0, d, L, floor, top, n_fl, i == door_edge, near_, mid_, r2_)
''','''            # v103: sills and lintels only on walls that face a road; a quarter of all house points were on walls nobody drives past
            see_ = near_ and (i == door_edge or self.wall_seen(p0, p1, d))
            self.notes["walls_seen" if see_ else "walls_plain"] = self.notes.get("walls_seen" if see_ else "walls_plain", 0) + 1
            BD.house_wall(A_, sty_, p0, d, L, floor, top, n_fl, i == door_edge, see_, mid_, r2_)
'''),
('''    def road_frame(self, px, py):
''','''    def wall_seen(self, p0, p1, d):
        """does a road run within some 40 m in front of this wall (d: along it, the outside on its right)"""
        m, n = (np.asarray(p0, float) + np.asarray(p1, float)) / 2, np.array([d[1], -d[0]], float)
        for q, r in ((8.0, 7.0), (20.0, 10.0), (34.0, 10.0)):
            for s in (-0.6, 0.0, 0.6):
                p = m + n * q + np.asarray(d, float) * s * q
                if self.road_dist(float(p[0]), float(p[1])) - self.hw < r:
                    return True
        return False

    def road_frame(self, px, py):
''')])
edit("bld.py",[('''0, .07, zb + h - .02, zb + h + .1, "fb")''','''0, .07, zb + h - .02, zb + h + .1, "f")''')])
