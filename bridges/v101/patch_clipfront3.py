s = open("detail_build.py", encoding="utf-8").read()
old = '''                    if pieces:
                        self.notes["buildings_front_clipped"] = self.notes.get("buildings_front_clipped", 0) + 1
                if not pieces:'''
new = '''                    if pieces:
                        self.notes["buildings_front_clipped"] = self.notes.get("buildings_front_clipped", 0) + 1
                        fc_ = True
                if not pieces:'''
assert s.count(old) == 1
s = s.replace(old, new)
old = '''                pieces = []
                if area > 160.0 and self.S is not None and self.S.get("net") is not None:
                    pieces = [q_ for q_ in WK.clip_off_roads(self, P) if poly_area(q_) > 0.35 * area or poly_area(q_) > 250.0]'''
new = '''                pieces = []
                fc_ = False
                if area > 160.0 and self.S is not None and self.S.get("net") is not None:
                    pieces = [q_ for q_ in WK.clip_off_roads(self, P) if poly_area(q_) > 0.35 * area or poly_area(q_) > 250.0]'''
assert s.count(old) == 1
s = s.replace(old, new)
old = '''                    if min(self.road_dist(float(rc_[0] + u_ * ra_ * ct_ - v_ * rb_ * st2_), float(rc_[1] + u_ * ra_ * st2_ + v_ * rb_ * ct_))
                           for u_ in np.linspace(-1, 1, 13) for v_ in np.linspace(-1, 1, 9)) < self.hw + 0.2:
                        self.notes["roofs_over_streets_skipped"] = self.notes.get("roofs_over_streets_skipped", 0) + 1
                        continue'''
new = '''                    if min(self.road_dist(float(rc_[0] + u_ * ra_ * ct_ - v_ * rb_ * st2_), float(rc_[1] + u_ * ra_ * st2_ + v_ * rb_ * ct_))
                           for u_ in np.linspace(-1, 1, 13) for v_ in np.linspace(-1, 1, 9)) < self.hw + 0.2:
                        tr_ = self._trim_rect(rc_, ra_, rb_, rt_, 0.45 * area) if fc_ else None
                        if tr_ is None:
                            self.notes["roofs_over_streets_skipped"] = self.notes.get("roofs_over_streets_skipped", 0) + 1
                            continue
                        q_ = tr_                         # v101b: its rectangle, the street side trimmed back
                        self.notes["buildings_front_trimmed"] = self.notes.get("buildings_front_trimmed", 0) + 1'''
assert s.count(old) == 1
s = s.replace(old, new)
old = '''    def _push_off(self, P, mg):'''
new = '''    def _trim_rect(self, rc, ra, rb, rt, min_area):
        """v101b: a house's rectangle (centre rc, half sides ra, rb, angle rt) with the side(s) over a street moved back,
        0.5 m at a time, until no point of it is within 0.2 m of a carriageway; None if less than min_area is left"""
        ct, st = math.cos(rt), math.sin(rt)
        lo, hi = np.array([-ra, -rb]), np.array([ra, rb])
        for _ in range(60):
            if (hi[0] - lo[0]) * (hi[1] - lo[1]) < min_area or (hi - lo).min() < 3.0:
                return None
            bad = []
            for u in np.linspace(lo[0], hi[0], 11):
                for v in np.linspace(lo[1], hi[1], 7):
                    if self.road_dist(float(rc[0] + u * ct - v * st), float(rc[1] + u * st + v * ct)) < self.hw + 0.2:
                        bad.append((u, v))
            if not bad:
                C = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
                return np.array([(rc[0] + u * ct - v * st, rc[1] + u * st + v * ct) for u, v in C])
            m = np.mean(bad, 0)
            c, h = (lo + hi) / 2, (hi - lo) / 2
            k = int(np.argmax(np.abs(m - c) / h))          # the side the street lies over
            if m[k] > c[k]:
                hi[k] -= 0.5
            else:
                lo[k] += 0.5
        return None

    def _push_off(self, P, mg):'''
assert s.count(old) == 1
s = s.replace(old, new)
open("detail_build.py", "w", encoding="utf-8").write(s)
print("ok")
