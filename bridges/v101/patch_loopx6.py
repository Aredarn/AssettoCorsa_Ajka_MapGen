s = open("build_track.py", encoding="utf-8").read()
old = '''        if min(dA, dB) > 4.0:
            log("loop crosses itself at (%.0f, %.0f), km %.3f / %.3f: no OSM bridge on either pass, left as it is" % (
                p[0], p[1], sa / 1000, sb / 1000))
            continue
        (s_up, i_up), (s_low, i_low) = ((sa, ia), (sb, ib)) if dA < dB else ((sb, ib), (sa, ia))'''
new = '''        v1, v2 = L[(ia + 1) % N] - L[ia], L[(ib + 1) % N] - L[ib]
        sn = abs(v1[0] * v2[1] - v1[1] * v2[0]) / max(np.hypot(*v1) * np.hypot(*v2), 1e-9)
        if min(dA, dB) > 4.0 or max(dA, dB) < 4.0 or sn < 0.3:
            log("loop crosses itself at (%.0f, %.0f), km %.3f / %.3f: %s, left as it is" % (
                p[0], p[1], sa / 1000, sb / 1000, "no OSM bridge on either pass" if min(dA, dB) > 4.0 else
                ("both passes on a bridge" if max(dA, dB) < 4.0 else "the same road twice")))
            continue
        (s_up, i_up), (s_low, i_low) = ((sa, ia), (sb, ib)) if dA < dB else ((sb, ib), (sa, ia))'''
assert s.count(old) == 1
s = s.replace(old, new)
old = '''        v1, v2 = L[(i_up + 1) % N] - L[i_up], L[(i_low + 1) % N] - L[i_low]
        sn = abs(v1[0] * v2[1] - v1[1] * v2[0]) / max(np.hypot(*v1) * np.hypot(*v2), 1e-9)
        half ='''
new = '''        half ='''
assert s.count(old) == 1
s = s.replace(old, new)
open("build_track.py", "w", encoding="utf-8").write(s)
print("ok")
