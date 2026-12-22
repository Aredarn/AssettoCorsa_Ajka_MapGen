"""kn5share.py <merged dir> [--dry]: one copy of each texture for the whole map (v101 point 9, in-game RAM).

Assetto Corsa looks textures up by name across the kn5s of a track: a kn5 may carry none of the textures its materials
use when a kn5 loaded before it carries them (berowra_valley_national_park's asquith_start.kn5 carries 0 textures and
uses 6 of berowra_valley_national_park.kn5, listed before it; assettocorsamods.net "How to save Track kn5 without
Textures": a texture is loaded once, from the first kn5). v100 carried the same 363 MB five times (1432 MB).

So for each kn5 of the merged build (in models_*.ini order):
  - a texture that a kn5 listed before it in EVERY models_*.ini that lists it carries with the same bytes: left out;
  - a texture with the same name as another kn5's but other bytes (det_shopatlas_diff.dds, det_fs_diff.dds: each
    region's own): renamed <name>__<kn5>.dds here and in this kn5's materials, so no region shows another's picture.
The first kn5 in the inis (ajka_devecser_scenery.kn5) keeps all its textures.

Never writes through a file: each kn5 is written as <name>.share.tmp, checked, then moved over the old name (a new file;
the merged dirs' kn5s are hard links to the regions' out_*/ac_track ones, which keep their full textures). Refuses
ajka_bakony_v100 and anything in the game folder."""
import hashlib
import json
import os
import re
import struct
import sys

U = lambda b, p: struct.unpack_from("<i", b, p)[0]       # noqa: E731


def s_(t):
    b = t.encode("utf8")
    return struct.pack("<i", len(b)) + b


def st(b, p):
    n = U(b, p)
    return b[p + 4:p + 4 + n].decode("utf8", "replace"), p + 4 + n


def read(f):
    """header bytes, [(name, md5, offset, size)], version, offset of the materials"""
    with open(f, "rb") as fh:
        h = fh.read(14)
        v = U(h, 6)
        hl = 10 + (4 if v > 5 else 0)
        fh.seek(hl)
        n = U(fh.read(4), 0)
        p = hl + 4
        tex = []
        for _ in range(n):
            fh.seek(p)
            b = fh.read(8)
            ln = U(b, 4)
            nm = fh.read(ln - 0)[:ln]
            fh.seek(p + 8)
            nm = fh.read(ln).decode("utf8", "replace")
            sz = U(fh.read(4), 0)
            md = hashlib.md5(fh.read(sz)).hexdigest()
            tex.append((nm, md, p, 8 + ln + 4 + sz))
            p += 8 + ln + 4 + sz
    return h[:hl], tex, v, p


def materials(f, v, p):
    """the materials section as bytes, its end offset, and the texture names it uses"""
    with open(f, "rb") as fh:
        fh.seek(p)
        b = fh.read(8 << 20)
    q = 0
    n = U(b, q)
    q += 4
    used = set()
    for _ in range(n):
        _, q = st(b, q)
        _, q = st(b, q)
        q += 2 + (4 if v > 4 else 0)
        for k in (0, 1):
            c = U(b, q)
            q += 4
            for _ in range(c):
                _, q = st(b, q)
                q += 40 if k == 0 else 4
                if k:
                    t, q = st(b, q)
                    used.add(t)
    return b[:q], p + q, used


def rename_in_materials(mb, v, ren):
    out = bytearray(mb[:4])
    q = 4
    for _ in range(U(mb, 0)):
        a = q
        _, q = st(mb, q)
        _, q = st(mb, q)
        q += 2 + (4 if v > 4 else 0)
        c = U(mb, q)
        q += 4
        for _ in range(c):
            _, q = st(mb, q)
            q += 40
        c = U(mb, q)
        q += 4
        out += mb[a:q]
        for _ in range(c):
            a = q
            _, q = st(mb, q)
            q += 4
            out += mb[a:q]
            t, q = st(mb, q)
            out += s_(ren.get(t, t))
    assert q == len(mb)
    return bytes(out)


def main():
    d = os.path.normpath(sys.argv[1])
    dry = "--dry" in sys.argv
    if os.path.basename(d) == "ajka_bakony_v100" or "assettocorsa" in d.lower().replace("\\", "/").split("/"):
        sys.exit("refused: %s is installed in the game / is the game folder" % d)
    inis = [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.startswith("models_") and f.endswith(".ini")]
    orders = [re.findall(r"^FILE=(.+?)\s*$", open(f, encoding="utf-8").read(), re.M) for f in inis]
    kns = []
    for o in orders:
        kns += [k for k in o if k not in kns and not k.startswith("layout_")]
    before = {}                                           # kn5 -> kn5s listed before it in every ini that lists it
    for k in kns:
        sets = [set(o[:o.index(k)]) for o in orders if k in o]
        before[k] = set.intersection(*sets) if sets else set()
    info = {k: read(os.path.join(d, k)) for k in kns}
    md = {}                                               # name -> {md5: first kn5 carrying it}
    for k in kns:
        for nm, m, _, _ in info[k][1]:
            md.setdefault(nm, {}).setdefault(m, k)
    final = {}                                            # (name, md5) -> its name in every kn5 that has it
    for nm, vs in md.items():
        for i, (m, k0) in enumerate(vs.items()):
            base, ext = os.path.splitext(nm)
            final[(nm, m)] = nm if i == 0 else "%s__%s%s" % (base, os.path.splitext(k0)[0], ext)
    rep = {"order": kns, "files": {}}
    tot0 = tot1 = 0
    for k in kns:
        f = os.path.join(d, k)
        hd, tex, v, pm = info[k]
        mb, pn, used = materials(f, v, pm)
        keep, drop = [], []
        ren = {nm: final[(nm, m)] for nm, m, _, _ in tex if final[(nm, m)] != nm}
        for nm, m, off, sz in tex:
            carried = any(nm == n2 and m == m2 for k2 in before[k] for n2, m2, _, _ in info[k2][1])
            if carried:
                drop.append((nm, sz))
                continue
            keep.append((nm, off, sz))
        # every texture this kn5's materials use is carried by it or by a kn5 loaded before it in every ini
        reach = {ren.get(n, n) for n, _, _ in keep} | {final[(n, m)] for k2 in before[k] for n, m, _, _ in info[k2][1]}
        miss = sorted({ren.get(t, t) for t in used} - reach)
        size0 = os.path.getsize(f)
        saved = sum(s for _, s in drop)
        rep["files"][k] = dict(textures=len(tex), dropped=len(drop), dropped_mb=round(saved / 2 ** 20, 1), renamed=ren,
                               missing=miss, size_mb=round(size0 / 2 ** 20), new_size_mb=round((size0 - saved) / 2 ** 20))
        tot0 += size0
        tot1 += size0 - saved
        print("%-32s textures %3d, left out %3d (%.0f MB, carried by %s), renamed %s, unreachable %s" % (
            k, len(tex), len(drop), saved / 2 ** 20, "/".join(sorted(before[k])) or "-", ren or "-", miss or "none"), flush=True)
        if miss:
            sys.exit("STOP: %s would use textures nothing before it carries: %s" % (k, miss[:5]))
        if dry or (not drop and not ren):
            continue
        tmp = f + ".share.tmp"
        with open(f, "rb") as src, open(tmp, "wb") as out:
            out.write(hd)
            out.write(struct.pack("<i", len(keep)))
            for nm, off, sz in keep:
                src.seek(off)
                b = src.read(sz)
                ln = U(b, 4)
                if nm in ren:
                    b = b[:4] + s_(ren[nm]) + b[8 + ln:]
                out.write(b)
            out.write(rename_in_materials(mb, v, ren) if ren else mb)
            src.seek(pn)
            while True:
                b = src.read(1 << 24)
                if not b:
                    break
                out.write(b)
        # check: the new file reads, the same materials, the kept textures, the same nodes after them
        hd2, tex2, v2, pm2 = read(tmp)
        mb2, pn2, used2 = materials(tmp, v2, pm2)
        assert [t[0] for t in tex2] == [ren.get(n, n) for n, _, _ in keep], k
        assert {ren.get(t, t) for t in used} == used2, k
        assert os.path.getsize(tmp) - pn2 == size0 - pn, k
        os.replace(tmp, f)
    rep["total_mb"] = [round(tot0 / 2 ** 20), round(tot1 / 2 ** 20)]
    json.dump(rep, open(os.path.join(d, "kn5share.json"), "w"), indent=1)
    print("%s: kn5s %.0f MB -> %.0f MB%s" % (d, tot0 / 2 ** 20, tot1 / 2 ** 20, " (dry run)" if dry else ""))


main()
