s = open("detail_build.py", encoding="utf-8").read()
old = '''    def pole(self, p, yaw):
        x, y, z = p
        self.pole_xy.append((x, y))'''
new = '''    def pole(self, p, yaw):
        x, y, z = p
        if self.wire_blocked([(x, y, z + 7.0)]):           # (v101: none through the loop's own bridge)
            self.notes["poles_under_a_deck_dropped"] = self.notes.get("poles_under_a_deck_dropped", 0) + 1
            return
        self.pole_xy.append((x, y))'''
assert s.count(old) == 1
s = s.replace(old, new)
open("detail_build.py", "w", encoding="utf-8").write(s)

s = open("streets.py", encoding="utf-8").read()
old = '''        for i_, (q, zg, nv, yaw, side) in enumerate(poles_):
            if deg_[i_] == 0:
                n_drop += 1
                continue'''
new = '''        for i_, (q, zg, nv, yaw, side) in enumerate(poles_):
            if deg_[i_] == 0:
                n_drop += 1
                continue
            if hasattr(B, "wire_blocked") and B.wire_blocked([(q[0], q[1], zg + 7.0)]):   # (v101: under the loop's bridge)
                B.notes["poles_under_a_deck_dropped"] = B.notes.get("poles_under_a_deck_dropped", 0) + 1
                continue'''
assert s.count(old) == 1
s = s.replace(old, new)
open("streets.py", "w", encoding="utf-8").write(s)
print("ok")
