"""v101 point 7: power lines. detail_build.power_lines rewritten, Mapillary utility poles chained into lines with wires."""
import re
f="detail_build.py"; s=open(f,encoding="utf8").read()
a=s.index("    def power_lines(self, lines):"); b=s.index("    def pole(self, p, yaw):")
new='''    def power_lines(self, lines):
        """OSM minor_line (and power=line under 100 kV) on concrete poles, three sagging wires between every two poles.
        v101 (the driver: "the poles are still not joined up in many places"): every pole on this region's own ground
        is kept (it was dropped more than 160 m from a road, and its two spans with it), spans up to 320 m get wires
        (they stopped at 120 m), a pole shared by two OSM ways is built once, a pole on any road surface is moved off it."""
        has_g = self.c.get("has_ground") if isinstance(self.c, dict) else None
        if not hasattr(self, "_pw_at"):
            self._pw_at = {}                                            # (x, y) rounded -> pole (x, y, z)
            self._pw_spans = set()
        n_poles = n_spans = 0
        for line in lines:
            P = np.asarray(line, float)
            if len(P) < 2:
                continue
            poles, keys, fresh = [], [], []
            for px, py in P:
                key = (int(round(px)), int(round(py)))
                keys.append(key)
                if key in self._pw_at:
                    poles.append(self._pw_at[key])
                    fresh.append(False)
                    continue
                if has_g is not None and not has_g(float(px), float(py)):
                    poles.append(None)                                  # (another region's ground: its pole)
                    fresh.append(False)
                    continue
                if self.road_dist(px, py) - self.hw < 1.2:              # never on a carriageway or a street
                    px, py = self.off_asphalt(px, py, 1.5)
                p = (float(px), float(py), float(self.ground(px, py)))
                self._pw_at[key] = p
                poles.append(p)
                fresh.append(True)
            for k in range(len(poles)):
                p = poles[k]
                if p is None or not fresh[k]:
                    continue
                a = poles[k - 1] if k > 0 and poles[k - 1] else p
                b = poles[k + 1] if k + 1 < len(poles) and poles[k + 1] else p
                yaw = math.atan2(b[1] - a[1], b[0] - a[0]) if (a is not b) else 0.0
                self.pole(p, yaw)
                n_poles += 1
            for k in range(len(poles) - 1):
                a, b = poles[k], poles[k + 1]
                if a is None or b is None:
                    continue
                sk = (min(keys[k], keys[k + 1]), max(keys[k], keys[k + 1]))
                if sk in self._pw_spans:
                    continue
                if self.wire_span(a, b, 8.55, (-0.7, 0.0, 0.7), 320.0):
                    self._pw_spans.add(sk)
                    n_spans += 1
        self.notes["power_poles"] = self.notes.get("power_poles", 0) + n_poles
        self.notes["power_spans"] = self.notes.get("power_spans", 0) + n_spans

    def wire_span(self, a, b, h, offs, max_span):
        """sagging wires from pole a to pole b (x, y, ground z), `h` m up, `offs` across the line; False if not drawn"""
        span = math.hypot(b[0] - a[0], b[1] - a[1])
        if span < 5 or span > max_span:
            return False
        yaw = math.atan2(b[1] - a[1], b[0] - a[0])
        px_, py_ = -math.sin(yaw), math.cos(yaw)
        sag = min(0.00025 * span * span + 0.15, 0.025 * span, 3.8)      # (22 kV: ~0.5 m at 40 m, ~2.5 m at 100 m)
        for off in offs:
            pts = []
            for t in np.linspace(0, 1, 9):
                pts.append((a[0] + (b[0] - a[0]) * t + px_ * off, a[1] + (b[1] - a[1]) * t + py_ * off,
                            (a[2] + h) * (1 - t) + (b[2] + h) * t - 4 * sag * t * (1 - t)))
            self.g.tube("det_wire", pts, 0.012, sides=3)
        return True

    def mly_pole(self, x, y, yaw):
        """a Mapillary utility pole: kept back, joined into lines at the end (mly_pole_lines)"""
        if not hasattr(self, "_mly_poles"):
            self._mly_poles = []
        self._mly_poles.append((float(x), float(y), float(yaw)))

    def mly_pole_lines(self):
        """v101: the Mapillary utility poles used to stand alone, each with a cross arm and no wire (the driver: "the
        power poles are still not joined up"). Now they are joined: each pole to its nearest pole ahead and behind
        along its road (same side, 18-95 m, within 35 degrees of the road), chain ends to a near OSM pole the same way;
        a pole that joins nothing is left out (a lone detection, often a lamp post or a sign post). Poles within 12 m
        of an OSM pole are the OSM pole."""
        Q = getattr(self, "_mly_poles", [])
        if not Q:
            return
        osm = np.array([(p[0], p[1]) for p in getattr(self, "_pw_at", {}).values()]) if getattr(self, "_pw_at", None) else np.zeros((0, 2))
        osm_z = [p for p in getattr(self, "_pw_at", {}).values()] if getattr(self, "_pw_at", None) else []
        keep = []
        for x, y, yaw in Q:
            if len(osm) and np.min(np.hypot(osm[:, 0] - x, osm[:, 1] - y)) < 12.0:
                continue
            if any(math.hypot(x - q[0], y - q[1]) < 8.0 for q in keep[-40:]):
                continue                                               # (the same pole seen from two photos)
            keep.append((x, y, yaw))
        if not keep:
            return
        K_ = np.array([(q[0], q[1]) for q in keep])
        T_ = np.array([(math.cos(q[2]), math.sin(q[2])) for q in keep])
        links = [[None, None] for _ in keep]                         # (ahead, behind) along the road's direction
        cosmax = math.cos(math.radians(35.0))
        for i in range(len(keep)):
            d = K_ - K_[i]
            L = np.hypot(d[:, 0], d[:, 1])
            al = (d @ T_[i]) / np.maximum(L, 1e-9)
            for slot, sgn in ((0, 1.0), (1, -1.0)):
                c = np.nonzero((L > 18.0) & (L < 95.0) & (al * sgn > cosmax))[0]
                if len(c):
                    links[i][slot] = int(c[np.argmin(L[c])])
        pairs = set()
        for i, (f_, b_) in enumerate(links):
            for j in (f_, b_):
                if j is not None and i in links[j]:                     # both agree: a real neighbour
                    pairs.add((min(i, j), max(i, j)))
        deg = np.zeros(len(keep), int)
        for i, j in pairs:
            deg[i] += 1
            deg[j] += 1
        # chain ends: to a near OSM pole along the road
        to_osm = []
        for i in np.nonzero(deg == 1)[0]:
            if not len(osm):
                break
            d = osm - K_[i]
            L = np.hypot(d[:, 0], d[:, 1])
            al = np.abs(d @ T_[i]) / np.maximum(L, 1e-9)
            c = np.nonzero((L > 18.0) & (L < 95.0) & (al > cosmax))[0]
            if len(c):
                to_osm.append((int(i), int(c[np.argmin(L[c])])))
        used = deg > 0
        Z = {}
        n_p = n_s = 0
        for i in np.nonzero(used)[0]:
            x, y, yaw = keep[i]
            qx, qy = self.off_asphalt(x, y, 1.5)
            Z[i] = (qx, qy, float(self.ground(qx, qy)))
            self.pole(Z[i], yaw)
            n_p += 1
        for i, j in sorted(pairs):
            n_s += bool(self.wire_span(Z[i], Z[j], 8.55, (-0.7, 0.0, 0.7), 120.0))
        for i, k in to_osm:
            n_s += bool(self.wire_span(Z[i], osm_z[k], 8.55, (-0.7, 0.0, 0.7), 120.0))
        self.notes["mly_poles_joined"] = n_p
        self.notes["mly_pole_spans"] = n_s
        self.notes["mly_poles_alone_left_out"] = int(len(keep) - n_p)

'''
s=s[:a]+new+s[b:]
# Mapillary poles (both readers) go through mly_pole
old1='''                if len(poles) and np.min(np.hypot(poles[:, 0] - px, poles[:, 1] - py)) < 12.0:
                    continue                                          # already there from OSM
                self.g.box("det_concrete", (px, py, z - 0.6), (0.26, 0.2, 9.4), yaw=yaw, tile=2.7)
                self.g.box("det_metal", (px, py, z + 8.25), (1.7, 0.08, 0.1), yaw=yaw, uv_full=True)
                nb["pole"] += 1'''
new1='''                self.mly_pole(px, py, yaw)                            # (joined into lines at the end)
                nb["pole"] += 1'''
assert s.count(old1)==1; s=s.replace(old1,new1)
old2='''                qx, qy = self.off_asphalt(px, py, 1.5)
                z = self.ground(qx, qy)
                self.g.box("det_concrete", (qx, qy, z - 0.6), (0.26, 0.2, 9.4), yaw=yaw, tile=2.7)
                self.g.box("det_metal", (qx, qy, z + 8.25), (1.7, 0.08, 0.1), yaw=yaw, uv_full=True)
                n["pole"] += 1'''
new2='''                self.mly_pole(px, py, yaw)                            # (joined into lines at the end)
                n["pole"] += 1'''
assert s.count(old2)==1; s=s.replace(old2,new2)
# the HV lines are the pylons' (town_extras): no concrete poles on them from the loop corridor either
old3='''            if t.get("power") in ("minor_line", "line"):
                out["power"].append(L)'''
new3='''            if t.get("power") == "minor_line" or (t.get("power") == "line" and not _hv(t)):
                out["power"].append(L)'''
assert s.count(old3)==1; s=s.replace(old3,new3)
old4='''            if t_.get("power") == "line" and t_.get("voltage") and float(str(t_["voltage"]).split(";")[0] or 0) >= 100000:
                continue                                              # (the high-voltage lines are the pylons')'''
new4='''            if t_.get("power") == "line" and _hv(t_):
                continue                                              # (the high-voltage lines are the pylons')'''
assert s.count(old4)==1; s=s.replace(old4,new4)
old5='''    if mly_local:
        B.mapillary(mly_local)
    if ctx.get("mly_open") and B.S is not None:
        B.mapillary_open(ctx["mly_open"])'''
new5='''    if mly_local:
        B.mapillary(mly_local)
    if ctx.get("mly_open") and B.S is not None:
        B.mapillary_open(ctx["mly_open"])
    try:
        B.mly_pole_lines()
    except Exception as e:  # noqa
        print("[track] mapillary pole lines skipped:", e)'''
assert s.count(old5)==1; s=s.replace(old5,new5)
# _hv helper at module level, before the class
hv='''

def _hv(t):
    """a power=line of 100 kV and more (or one OSM gives no voltage: in this area those are the 132 kV lines on pylons)"""
    v = str(t.get("voltage") or "").split(";")[0].strip()
    try:
        return float(v) >= 100000 if v else True
    except ValueError:
        return True
'''
k=s.index("\nclass ")
s=s[:k]+hv+s[k:]
open(f,"w",encoding="utf8").write(s); print("ok")
