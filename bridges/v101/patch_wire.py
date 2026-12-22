s = open("detail_build.py", encoding="utf-8").read()
old = '''    def wire_span(self, a, b, h, offs, max_span):'''
new = '''    def wire_blocked(self, pts):
        """v101: True if a wire through these points passes less than 5 m over a deck of the loop road (a pole line
        along the road under the loop's own bridge strung its wires 2 m over the deck)"""
        D = getattr(self, "_deck_pts", None)
        if D is None:
            rows = []
            hwa = np.asarray(self.hwv if self.hwv is not None else np.full(self.N, self.hw), float)
            for d in ((self.c.get("streets") or {}).get("loop_decks") or ()):
                for i in np.asarray(d["span"], int):
                    rows.append((self.cx[i], self.cy[i], self.cz[i], hwa[i] + 2.0))
            D = self._deck_pts = np.array(rows, float).reshape(-1, 4)
        if not len(D):
            return False
        for p in pts:
            d = np.hypot(D[:, 0] - p[0], D[:, 1] - p[1])
            m = d < D[:, 3]
            if m.any() and p[2] < D[m, 2].max() + 5.0:
                return True
        return False

    def wire_span(self, a, b, h, offs, max_span):'''
assert s.count(old) == 1
s = s.replace(old, new)
old = '''        sag = min(0.00025 * span * span + 0.15, 0.025 * span, 3.8)      # (22 kV: ~0.5 m at 40 m, ~2.5 m at 100 m)
        for off in offs:'''
new = '''        sag = min(0.00025 * span * span + 0.15, 0.025 * span, 3.8)      # (22 kV: ~0.5 m at 40 m, ~2.5 m at 100 m)
        if self.wire_blocked([(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t,
                               (a[2] + h) * (1 - t) + (b[2] + h) * t - 4 * sag * t * (1 - t)) for t in np.linspace(0, 1, 17)]):
            self.notes["wire_spans_under_a_deck_dropped"] = self.notes.get("wire_spans_under_a_deck_dropped", 0) + 1
            return False
        for off in offs:'''
assert s.count(old) == 1
s = s.replace(old, new)
open("detail_build.py", "w", encoding="utf-8").write(s)

s = open("streets.py", encoding="utf-8").read()
old = '''    (qa, za, na), (qb, zb, nb) = a, b
    for off, h, sag, r in ((-0.6, 8.15, 0.35, 0.011), (0.0, 8.2, 0.35, 0.011), (0.6, 8.15, 0.35, 0.011), (0.12, 7.2, 0.5, 0.02)):'''
new = '''    (qa, za, na), (qb, zb, nb) = a, b
    if hasattr(B, "wire_blocked") and B.wire_blocked([(*(qa * (1 - f) + qb * f), (za + 7.2) * (1 - f) + (zb + 7.2) * f - 2 * f * (1 - f))
                                                      for f in np.linspace(0, 1, 17)]):
        B.notes["wire_spans_under_a_deck_dropped"] = B.notes.get("wire_spans_under_a_deck_dropped", 0) + 1
        return 0                                       # (v101: not strung through the loop's own bridge)
    for off, h, sag, r in ((-0.6, 8.15, 0.35, 0.011), (0.0, 8.2, 0.35, 0.011), (0.6, 8.15, 0.35, 0.011), (0.12, 7.2, 0.5, 0.02)):'''
assert s.count(old) == 1
s = s.replace(old, new)
open("streets.py", "w", encoding="utf-8").write(s)
print("ok")
