s = open("bridges_auto.py", encoding="utf-8").read()
for a, b in [('''and "path" in (decks[kd].get("over") or ()):''', '''and "path" in (decks[kd].get("over") or ()) and \\
                            not {"road", "rail"} & set(decks[kd]["over"]):'''),
('''            if ways[n]["cls"] == "cycleway":
                decks[kd]["floor"] = min(zt, zw)''', '''            if ways[n]["cls"] == "cycleway" and not {"road", "rail"} & set(decks[kd].get("over") or ()):
                decks[kd]["floor"] = min(zt, zw)'''),
('''        k = near & (e2 > 0.6) & (o < 7.0) & (zp > zf)
''', '''        k = near & (e2 > 0.6) & (o < 7.0) & (zp > zf)
        cy = np.nonzero(np.array([w_["cls"] == "cycleway" for w_ in S["ways"]])[np.asarray(S["swid"], int)])[0]
        for q in np.nonzero(k)[0] if len(cy) else ():      # (not the path's own rows: its edges would hang in the air)
            if np.hypot(S["sx"][cy] - pts[q, 0], S["sy"][cy] - pts[q, 1]).min() < 4.0:
                k[q] = False
''')]:
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open("bridges_auto.py", "w", encoding="utf-8").write(s)
