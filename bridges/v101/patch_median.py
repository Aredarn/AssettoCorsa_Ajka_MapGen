s = open("detail_build.py", encoding="utf-8").read()
def r(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:90])
    s = s.replace(a, b)
r('''    def wire_blocked(self, pts):
''', '''    def in_median(self, x, y):
        """v101: True between the two carriageways of a divided road (a one-way street on either side, run the opposite
        way, the loop road may be one of them; or a corridor of dual.json). No power pole stands there in reality (Street
        View on road 8 before Veszprem): the photo detections scatter by metres"""
        M = getattr(self, "_oneway_pts", None)
        if M is None:
            rows = []
            for w in ((self.S or {}).get("ways") or ()):
                P = np.asarray(w["P"], float)
                if w.get("oneway") and not w.get("ring") and len(P) > 1 and w.get("cls") not in ("service", "cycleway", "footway", "path"):
                    t = np.gradient(P, axis=0)
                    t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
                    rows.append(np.c_[P, t, np.zeros(len(P))])
            if rows:
                rows.append(np.c_[self.cx, self.cy, self.tx, self.ty, np.ones(self.N)])
            M = self._oneway_pts = np.vstack(rows) if rows else np.zeros((0, 5))
        import dual as DU_
        a, sep = DU_.across([(x, y)])
        if a[0] < sep[0] / 2:
            return True
        if not len(M):
            return False
        v = M[:, :2] - (x, y)
        d = np.hypot(v[:, 0], v[:, 1])
        k = np.nonzero((d < 24.0) & (np.abs((v * M[:, 2:4]).sum(1)) < 0.4 * d + 1.5))[0]    # (abreast of the point)
        if len(k) < 2:
            return False
        i = k[np.argmin(d[k])]
        dt = M[k, 2:4] @ M[i, 2:4]
        opp = np.where((M[k, 4] > 0) | (M[i, 4] > 0), np.abs(dt) > 0.85, dt < -0.85)
        side = (v[k] @ v[i]) < -0.5 * d[k] * d[i]
        return bool((opp & side & (d[k] + d[i] < 30.0) & (M[k, 4] + M[i, 4] < 2)).any())

    def out_of_median(self, x, y):
        """the nearest spot on an outer verge, straight across the road (None if there is none within 32 m)"""
        _, _, _, _, nx, ny, _ = self.road_frame(x, y)
        for m in np.arange(2.0, 32.0, 1.0):
            for sg in (1.0, -1.0):
                q = (x + nx * sg * m, y + ny * sg * m)
                if self.road_dist(*q) - self.hw >= 1.5 and not self.in_median(*q):
                    return float(q[0]), float(q[1])
        return None

    def wire_blocked(self, pts):
''')
r('''                    px, py = self.off_asphalt(px, py, 1.5)
                p = (float(px), float(py), float(self.ground(px, py)))
                self._pw_at[key] = p
''', '''                    px, py = self.off_asphalt(px, py, 1.5)
                    if self.in_median(px, py):                          # (v101: moved out of the asphalt into the median)
                        px, py = self.out_of_median(px, py) or (px, py)
                        self.notes["power_poles_out_of_a_median"] = self.notes.get("power_poles_out_of_a_median", 0) + 1
                p = (float(px), float(py), float(self.ground(px, py)))
                self._pw_at[key] = p
''')
r('''            grp.append((float(np.mean([keep[j][0] for j in m_])), float(np.mean([keep[j][1] for j in m_])), keep[i][2]))
        keep = grp
''', '''            grp.append((float(np.mean([keep[j][0] for j in m_])), float(np.mean([keep[j][1] for j in m_])), keep[i][2]))
        n_g = len(grp)
        grp = [q for q in grp if not self.in_median(*self.off_asphalt(q[0], q[1], 1.5))]      # (before they are joined)
        self.notes["mly_poles_in_a_median_dropped"] = n_g - len(grp)
        keep = grp
''')
open("detail_build.py", "w", encoding="utf-8").write(s); print("ok")
