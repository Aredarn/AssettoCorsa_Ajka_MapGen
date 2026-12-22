def rep(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:90])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8", newline="\n").write(s)
rep("streets.py", [("(not B.lamp_room(float(q[0]), float(q[1]), 8.6) or", "(not B.post_room(float(q[0]), float(q[1]), 8.6) or"),
('''            B.g.box("det_concrete", (q[0], q[1], zg - 0.4), (0.24, 0.18, 9.0), yaw=yaw, tile=2.7)
            B.g.box("det_metal", (q[0], q[1], zg + 8.1)''', '''            B.__dict__.setdefault("_lamps", []).append((float(q[0]), float(q[1])))
            B.g.box("det_concrete", (q[0], q[1], zg - 0.4), (0.24, 0.18, 9.0), yaw=yaw, tile=2.7)
            B.g.box("det_metal", (q[0], q[1], zg + 8.1)''')])
rep("detail_build.py", [('''    def lamp_room(self, x, y, top=7.0):
''', '''    def over_road(self, x, y):
        """v101: True on the asphalt of the loop or of the street network (a track's or path's strip dips under it there)"""
        if self.road_dist(x, y) - self.hw < 0.05:
            return True
        if self.S is not None and self.S.get("net"):
            import roadnet as RN_
            return float(RN_.field_at(self.S, np.array([[x, y]]))[0]) < 0.05
        return False

    def lamp_room(self, x, y, top=7.0):
'''), ('''                V.append((xs[k] + nrm[k, 0] * half * s, ys[k] + nrm[k, 1] * half * s, z[k]))
''', '''                qx_, qy_ = xs[k] + nrm[k, 0] * half * s, ys[k] + nrm[k, 1] * half * s
                V.append((qx_, qy_, z[k] - (0.14 if not paved and self.over_road(qx_, qy_) else 0.0)))
''')])
rep("town_extras.py", [("lambda px, py: B.ground(px, py) + 0.07, group=\"vis\", tile=(2.6, 8.0), sides=0.2)",
 "lambda px, py: B.ground(px, py) + (-0.08 if B.over_road(float(px), float(py)) else 0.07), group=\"vis\", tile=(2.6, 8.0), sides=0.2)"),
 ("lambda px, py: B.ground(px, py) + 0.08, mat=\"det_gravel\", group=\"vis\", tile=(3.0, 6.0), sides=0.35)",
 "lambda px, py: B.ground(px, py) + (-0.08 if B.over_road(float(px), float(py)) else 0.08), mat=\"det_gravel\", group=\"vis\", tile=(3.0, 6.0), sides=0.35)")])
