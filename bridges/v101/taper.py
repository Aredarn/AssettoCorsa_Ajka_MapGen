"""taper.py: read only. Where dual.py's corridors widen / narrow (the concrete barrier's rule) and how wide the median is there"""
import sys, numpy as np
sys.path[:0] = ['.']
import dual as D
for k, c in enumerate(D.corridors()):
    s = np.arange(0.0, c["L"][-1], 4.0); C = D._pos(c, s, np.zeros(len(s)))
    sep = np.interp(s, c["L"], c["sep"]); gap = sep - D.W; t = (np.abs(np.gradient(sep, s)) > 0.004) & (gap > 0.7)
    print("corridor", k, "length %.0f" % s[-1], "gap min/med/max %.1f %.1f %.1f" % (gap.min(), np.median(gap), gap.max()))
    i = 0
    while i < len(s):
        if not t[i]: i += 1; continue
        j = i
        while j + 1 < len(s) and t[j + 1]: j += 1
        if (j - i) * 4 >= 12: print("  s %5.0f-%5.0f  (%.0f,%.0f)->(%.0f,%.0f) gap %.1f -> %.1f" % (s[i], s[j], *C[i], *C[j], gap[i], gap[j]))
        i = j + 1
