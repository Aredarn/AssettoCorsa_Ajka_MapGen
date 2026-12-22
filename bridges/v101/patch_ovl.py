"""v101 point 6 (things built into each other): building outlines indexed; wings of one block share their random
choices; a pushed-off building may not go into another one; Mapillary posts / signs / lamps not inside a building."""
f="detail_build.py"; s=open(f,encoding="utf8").read()
# 1) index of every building outline (after the wing split), and the helpers
old='''        if n_split_:
            self.notes["blocks_split_in_wings"] = n_split_
        buildings = exp_
'''
new='''        if n_split_:
            self.notes["blocks_split_in_wings"] = n_split_
        buildings = exp_
        self._index_buildings([np.asarray(b["poly"], float) for b in buildings if len(b["poly"]) >= 3])
'''
assert s.count(old)==1; s=s.replace(old,new)
old='''            if parts_:
                n_split_ += 1
                for q_ in parts_:
                    exp_.append(dict(b, poly=q_))'''
new='''            if parts_:
                n_split_ += 1
                tw_ = dict(tg0_)
                tw_["_wing_of"] = str(b.get("id"))             # (v101: the wings share height, colours, roof)
                for q_ in parts_:
                    exp_.append(dict(b, poly=q_, tags=tw_, wing=True))'''
assert s.count(old)==1; s=s.replace(old,new)
old='''    def _push_off(self, P, mg):'''
new='''    def _index_buildings(self, polys):
        """v101: every building outline in a 25 m grid (in_building / overlaps_building)"""
        self._bld_polys = polys
        self._bld_grid = {}
        for k, P in enumerate(polys):
            lo, hi = P.min(0), P.max(0)
            for gx in range(int(lo[0] // 25), int(hi[0] // 25) + 1):
                for gy in range(int(lo[1] // 25), int(hi[1] // 25) + 1):
                    self._bld_grid.setdefault((gx, gy), []).append(k)

    def in_building(self, x, y, margin=0.5, skip=None):
        """index of a building whose outline (grown by `margin`) holds (x, y), or None"""
        for k in getattr(self, "_bld_grid", {}).get((int(x // 25), int(y // 25)), ()):
            if k == skip:
                continue
            P = self._bld_polys[k]
            lo, hi = P.min(0) - margin, P.max(0) + margin
            if not (lo[0] < x < hi[0] and lo[1] < y < hi[1]):
                continue
            if point_in_poly(x, y, P) or (margin > 0 and _seg_dist(P, x, y) < margin):
                return k
        return None

    def out_of_buildings(self, x, y, margin=0.5, reach=3.0):
        """a post / sign / lamp foot inside a building: moved to the nearest free point within `reach` m, else None"""
        if self.in_building(x, y, margin) is None:
            return x, y
        for r in np.arange(0.5, reach + 0.01, 0.5):
            for a in np.linspace(0, 2 * math.pi, 16, endpoint=False):
                q = (x + r * math.cos(a), y + r * math.sin(a))
                if self.in_building(q[0], q[1], margin) is None and self.road_dist(q[0], q[1]) - self.hw >= 0.6:
                    return q
        return None

    def overlaps_building(self, Q, own=None, area=2.0):
        """does outline Q cover more than `area` m2 of another building (own: the outlines it may cover)?"""
        lo, hi = Q.min(0), Q.max(0)
        xs = np.arange(lo[0] + 0.5, hi[0], 1.0)
        ys = np.arange(lo[1] + 0.5, hi[1], 1.0)
        n = 0
        for x in xs:
            for y in ys:
                if point_in_poly(x, y, Q):
                    k = self.in_building(x, y, 0.0)
                    if k is not None and (own is None or k not in own):
                        n += 1
                        if n > area:
                            return True
        return False

    def _push_off(self, P, mg):'''
assert s.count(old)==1; s=s.replace(old,new)
# 2) a pushed building must not land in another one
old='''                if not pieces:
                    Q95_ = self._push_off(P, mg_)             # v95: shrunk / pushed off the carriageway instead of dropped
                    if Q95_ is not None:'''
new='''                if not pieces:
                    Q95_ = self._push_off(P, mg_)             # v95: shrunk / pushed off the carriageway instead of dropped
                    if Q95_ is not None and (b.get("wing") or self.overlaps_building(Q95_, own=self._own_idx(P))):
                        Q95_ = None                           # v101: not into the neighbour (nor a wing out of its block)
                        self.notes["pushed_into_neighbour_dropped"] = self.notes.get("pushed_into_neighbour_dropped", 0) + 1
                    if Q95_ is not None:'''
assert s.count(old)==1; s=s.replace(old,new)
old='''    def _index_buildings(self, polys):'''
new='''    def _own_idx(self, P):
        """the indexed outlines that are this building itself (same corners)"""
        c = np.asarray(P, float).mean(0)
        out = set()
        for k in getattr(self, "_bld_grid", {}).get((int(c[0] // 25), int(c[1] // 25)), ()):
            Q = self._bld_polys[k]
            if len(Q) == len(P) and np.allclose(Q.mean(0), c, atol=0.05):
                out.add(k)
        return out

    def _index_buildings(self, polys):'''
s=s.replace(old,new,1)
# 3) wings share their random choices
old='''        rng = np.random.default_rng(abs(hash((round(P[0, 0], 1), round(P[0, 1], 1)))) % (2 ** 32))'''
new='''        if tags.get("_wing_of"):                               # v101: one block, one look (no wing taller than its neighbour wing)
            rng = np.random.default_rng(int(__import__("zlib").crc32(tags["_wing_of"].encode())))
        else:
            rng = np.random.default_rng(abs(hash((round(P[0, 0], 1), round(P[0, 1], 1)))) % (2 ** 32))'''
assert s.count(old)==1; s=s.replace(old,new)
open(f,"w",encoding="utf8").write(s); print("ok")
