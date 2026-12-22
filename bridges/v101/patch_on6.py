import ast
def rep(f, pairs):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:90])
        s = s.replace(a, b)
    ast.parse(s)
    open(f, "w", encoding="utf-8", newline="\n").write(s); print("ok", f)
rep("detail_build.py", [("(a[2] + h) * (1 - t) + (b[2] + h) * t - 4 * sag * t * (1 - t)) for t in np.linspace(0, 1, 17)]):",
                         "(a[2] + h) * (1 - t) + (b[2] + h) * t - 4 * sag * t * (1 - t)) for t in np.linspace(0, 1, max(17, int(span / 1.5)))]):")])
rep("streets.py", [("                                                      for f in np.linspace(0, 1, 17)]):", "                                                      for f in np.linspace(0, 1, 41)]):")])
s = open("town_extras.py", encoding="utf-8").read()
i = s.index("            pull = 1.0\n"); j = s.index("                if pull < 1.0:\n")
s = s[:i] + '''            pull = 1.0
            if hasattr(B, "wire_blocked") and A and C:
                low_ = [(a_, min(C, key=lambda q: (q[0] - a_[0] - (P[k + 1, 0] - P[k, 0])) ** 2 + (q[1] - a_[1] - (P[k + 1, 1] - P[k, 1])) ** 2
                                 + 25.0 * (q[2] - a_[2]) ** 2)) for a_ in sorted(A, key=lambda q: q[2])[:3]]
                ff_ = np.linspace(0, 1, int(span / 1.3) + 2)           # (a cycle path is 3 m wide)

                def hangs_low(over):
                    return any(B.wire_blocked([(a_[0] + (c_[0] - a_[0]) * f, a_[1] + (c_[1] - a_[1]) * f,
                                                a_[2] + (c_[2] - a_[2]) * f - 4 * 0.028 * pull * span * f * (1 - f)) for f in ff_], over=over)
                               for a_, c_ in low_)
                for pull in (1.0, 0.8, 0.6, 0.45, 0.3, 0.2):
                    if not hangs_low(7.0):
                        break
                else:
                    B.notes["hv_spans_low_over_a_road"] = B.notes.get("hv_spans_low_over_a_road", 0) + 1
                    if hangs_low(4.6):                                 # (still in a car's way: not strung)
                        B.notes["hv_spans_in_a_road_dropped"] = B.notes.get("hv_spans_in_a_road_dropped", 0) + 1
                        continue
''' + s[j:]
ast.parse(s); open("town_extras.py", "w", encoding="utf-8", newline="\n").write(s); print("ok town_extras")
