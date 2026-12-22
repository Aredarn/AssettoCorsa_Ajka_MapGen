"""texref.py <tracks dir> [track ...]: read only. For tracks made of several kn5s: does any kn5 use textures it does not
carry itself (found in another kn5 of the same track)? That is how other tracks share one copy of a texture."""
import glob
import os
import struct
import sys

U = lambda m, p: struct.unpack_from("<i", m, p)[0]      # noqa: E731


def st(m, p):
    n = U(m, p)
    return m[p + 4:p + 4 + n].decode("utf8", "replace"), p + 4 + n


def head(f):
    """texture names carried, texture names used by the materials (reads only the start of the file)"""
    with open(f, "rb") as fh:
        m = fh.read(16)
        v = U(m, 6)
        fh.seek(0)
        p = 10 + (4 if v > 5 else 0)
        own = []
        buf = fh.read(p + 4)
        n = U(buf, p)
        pos = p + 4
        for _ in range(n):
            fh.seek(pos)
            b = fh.read(8)
            ln = U(b, 4)
            fh.seek(pos + 4)
            nm = fh.read(4 + ln)
            own.append(nm[4:].decode("utf8", "replace"))
            pos += 8 + ln
            fh.seek(pos)
            sz = U(fh.read(4), 0)
            pos += 4 + sz
        fh.seek(pos)
        m = fh.read(4 << 20)
    p = 0
    n = U(m, p)
    p += 4
    used = set()
    for _ in range(n):
        nm, p = st(m, p)
        sh, p = st(m, p)
        p += 2 + (4 if v > 4 else 0)
        for q in (0, 1):
            c = U(m, p)
            p += 4
            for _ in range(c):
                _, p = st(m, p)
                p += 40 if q == 0 else 4
                if q:
                    t, p = st(m, p)
                    used.add(t)
    return set(own), used


root = sys.argv[1]
names = sys.argv[2:] or sorted(os.listdir(root))
for t in names:
    ks = sorted(glob.glob(os.path.join(root, t, "*.kn5")))
    if len(ks) < 2:
        continue
    info = {}
    for k in ks:
        try:
            info[k] = head(k)
        except Exception as e:  # noqa
            print("  ?", k, e)
    allown = set().union(*[o for o, _ in info.values()]) if info else set()
    for k, (own, used) in info.items():
        miss = used - own
        if miss:
            found = miss & allown
            print("%-30s %-40s carries %4d uses %4d not carried %4d (in another kn5 %4d) e.g. %s" % (
                t, os.path.basename(k), len(own), len(used), len(miss), len(found), sorted(found)[:3]))
print("done")
