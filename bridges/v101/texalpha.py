"""texalpha.py <kn5>: read only (v101 point 9). For each DXT5 texture: is its alpha all opaque in the top level (then
DXT1 would hold it in half the bytes), and which materials / shaders use it."""
import struct
import sys

import numpy as np

U = lambda m, p: struct.unpack_from("<i", m, p)[0]  # noqa: E731


def st(m, p):
    n = U(m, p)
    return m[p + 4:p + 4 + n].decode("utf8", "replace"), p + 4 + n


def run(f):
    import mmap
    fh = open(f, "rb")
    m = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
    v = U(m, 6)
    p = 10 + (4 if v > 5 else 0)
    n = U(m, p)
    p += 4
    tex = {}
    for _ in range(n):
        p += 4
        nm, p = st(m, p)
        sz = U(m, p)
        b = m[p + 4:p + 4 + sz]
        p += 4 + sz
        if b[84:88] != b"DXT5":
            continue
        h, w = struct.unpack_from("<II", b, 12)
        nb = ((w + 3) // 4) * ((h + 3) // 4)
        blk = np.frombuffer(b, np.uint8, nb * 16, 128).reshape(nb, 16)
        opaque = bool(((blk[:, 0] == 255) & (blk[:, 1] == 255)).all())
        tex[nm] = (w, h, sz, opaque)
    n = U(m, p)
    p += 4
    users = {}
    for _ in range(n):
        nm, p = st(m, p)
        sh, p = st(m, p)
        bl, at = m[p], m[p + 1]
        p += 2 + (4 if v > 4 else 0)
        for q in (0, 1):
            c = U(m, p)
            p += 4
            for _ in range(c):
                sl, p = st(m, p)
                p += 40 if q == 0 else 4
                if q:
                    t, p = st(m, p)
                    users.setdefault(t, []).append("%s:%s:%s%s" % (nm, sh, sl, " AT" if at else ""))
    tot = sum(s for _, _, s, _ in tex.values())
    op = sum(s for _, _, s, o in tex.values() if o)
    print("DXT5 %d textures %.0f MB, opaque %d (%.0f MB, as DXT1 -%.0f MB)" % (len(tex), tot / 2 ** 20, sum(o for *_, o in tex.values()), op / 2 ** 20, op / 2 ** 21))
    for t, (w, h, s, o) in sorted(tex.items(), key=lambda kv: -kv[1][2]):
        if o:
            print("  opaque %-30s %5dx%-5d %5.1f MB  %s" % (t, w, h, s / 2 ** 20, users.get(t, [])[:3]))


run(sys.argv[1])
