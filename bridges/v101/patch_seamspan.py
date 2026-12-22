s=open("detail_build.py",encoding="utf-8").read()
old='''            for k in range(len(poles) - 1):
                a, b = poles[k], poles[k + 1]
                if a is None or b is None:
                    continue
                sk = (min(keys[k], keys[k + 1]), max(keys[k], keys[k + 1]))'''
new='''            for k in range(len(poles) - 1):
                a, b = poles[k], poles[k + 1]
                if (a is None) != (b is None) and has_g is not None:
                    # v101: a span over a region seam was left out by both regions (a pole without its wire at the
                    # seam); the region with the smaller end key builds it, to the other region's pole where it stands
                    mine_k, other_k = (k, k + 1) if a is not None else (k + 1, k)
                    if keys[mine_k] < keys[other_k]:
                        ox, oy = map(float, P[other_k])
                        if a is None:
                            a = (ox, oy, float(self.ground(ox, oy)))
                        else:
                            b = (ox, oy, float(self.ground(ox, oy)))
                        self.notes["power_spans_over_a_seam"] = self.notes.get("power_spans_over_a_seam", 0) + 1
                if a is None or b is None:
                    continue
                sk = (min(keys[k], keys[k + 1]), max(keys[k], keys[k + 1]))'''
assert s.count(old)==1; s=s.replace(old,new)
open("detail_build.py","w",encoding="utf-8").write(s); print("ok")
