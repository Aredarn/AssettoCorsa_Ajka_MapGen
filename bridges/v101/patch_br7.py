def sub(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:80])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8").write(s)
sub("detail_build.py", [
('''        deck = getattr(self, "_deck_ix", None)
        if deck is None:
            deck = self._deck_ix = {int(i) for d in ((self.c.get("streets") or {}).get("loop_decks") or ()) for i in d["span"]}
        chev = "chev" in mat
''', '''        chev = "chev" in mat
'''),
('''            if j in deck:
                continue
            x, y = at(j)''', '''            if self.on_deck(j):
                continue
            x, y = at(j)'''),
('''    def board_spot(self, mat, k''', '''    def on_deck(self, i):
        """v101: loop sample i lies on the loop's own bridge (nothing of the roadside stands there: it stood in the
        field under it)"""
        if getattr(self, "_deck_ix", None) is None:
            self._deck_ix = {int(k) for d in ((self.c.get("streets") or {}).get("loop_decks") or ()) for k in d["span"]}
        return int(i) in self._deck_ix

    def board_spot(self, mat, k'''),
('''            if not self.stretch[i] or self.inside_village[i] or near_j[i]:
                continue
            yaw = math.atan2(self.ty[i], self.tx[i])
            for side in (-1, 1):
                lat = side * (self.hw_at(i) + 0.8)''', '''            if not self.stretch[i] or self.inside_village[i] or near_j[i] or self.on_deck(i):
                continue
            yaw = math.atan2(self.ty[i], self.tx[i])
            for side in (-1, 1):
                lat = side * (self.hw_at(i) + 0.8)'''),
('''        lateral = lateral - math.copysign(self.hw - self.hw_at(i), lateral)     # follow the real road edge
        x0 =''', '''        if self.on_deck(i):
            return
        lateral = lateral - math.copysign(self.hw - self.hw_at(i), lateral)     # follow the real road edge
        x0 ='''),
])
sub("build_track.py", [
('''        for dx_, dy_, dr_ in (S_st or {}).get("over_loop") or ():    # v101''', '''        if loop_deck.any():                                          # v101: grass under the loop's own bridge, no crops
            di_ = np.nonzero(loop_deck)[0]
            dk_ = np.nonzero((tcls >= 4) & (cen[:, 0] > x[di_].min() - 20) & (cen[:, 0] < x[di_].max() + 20) &
                             (cen[:, 1] > y[di_].min() - 20) & (cen[:, 1] < y[di_].max() + 20))[0]
            if len(dk_):
                dd_ = np.hypot(cen[dk_, 0][:, None] - x[di_][None], cen[dk_, 1][:, None] - y[di_][None]).min(1)
                tcls[dk_[dd_ < hw + 9.0]] = 0
        for dx_, dy_, dr_ in (S_st or {}).get("over_loop") or ():    # v101'''),
])
print("ok")
