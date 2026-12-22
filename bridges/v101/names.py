"""names.py <kn5>: read only. Meshes grouped by name pattern (digits stripped) and drawn flag: count, vertex MB, materials."""
import collections, re, sys
sys.path[:0] = ['.', 'bridges']
import kn5r
S = collections.defaultdict(lambda: [0, 0, collections.Counter()])
for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(sys.argv[1]):
    k = (re.sub(r"\d+", "#", nm)[:28], rend, round(lod[1]))
    s = S[k]; s[0] += 1; s[1] += len(A) * 44 + len(I) * 6; s[2][mt] += len(A)
for k, s in sorted(S.items(), key=lambda kv: -kv[1][1])[:45]:
    print("%-30s drawn %d lodout %6d  meshes %6d  %7.1f MB  %s" % (k[0], k[1], k[2], s[0], s[1] / 2 ** 20, [m for m, _ in s[2].most_common(3)]))
