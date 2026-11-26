"""re-cut the collision meshes of an existing kn5 into compact pieces (kn5_writer.split_spatial: <= 20k triangles,
<= 500 m across) without a full rebuild; every other node is copied byte for byte.
usage: python kn5_resplit.py <in.kn5> <out.kn5> [zip_to_update]"""
import io, os, re, struct, sys, zipfile, shutil
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kn5_writer as K

PHYS = ("ROAD", "GRASS", "WALL", "SAND", "KERB")


def rd(f, fmt):
    return struct.unpack(fmt, f.read(struct.calcsize(fmt)))


def rs(f):
    n, = rd(f, '<i')
    return f.read(n).decode('utf-8', 'replace')


def _s(text):
    b = text.encode("utf-8")
    return struct.pack("<i", len(b)) + b


def resplit(src, dst, log=print):
    f = open(src, 'rb')
    head = io.BytesIO()
    magic = f.read(6)
    ver, = rd(f, '<I')
    extra = rd(f, '<i') if ver > 5 else None
    nt, = rd(f, '<i')
    tex_start = f.tell()
    for i in range(nt):
        rd(f, '<i'); rs(f); sz, = rd(f, '<i'); f.seek(sz, 1)
    nm, = rd(f, '<i')
    for i in range(nm):
        rs(f); rs(f); rd(f, '<bb')
        if ver > 4:
            rd(f, '<i')
        np_, = rd(f, '<i')
        for j in range(np_):
            rs(f); f.seek(40, 1)
        ntx, = rd(f, '<i')
        for j in range(ntx):
            rs(f); rd(f, '<i'); rs(f)
    nodes_start = f.tell()
    # root dummy
    kind, = rd(f, '<i'); root = rs(f); nch, = rd(f, '<i'); act = f.read(1); mtx = f.read(64)
    assert kind == 1
    nodes, n_split, n_new = [], 0, 0
    used = {}                 # key -> set of running numbers already taken

    def number(name):
        m = re.match(r"^(\d+)([A-Za-z]+?)(\d{3})?$", name)
        if not m:
            return None, None
        return m.group(2).upper(), int(m.group(1)) + 100 * int(m.group(3) or 0)

    raw = []
    for c in range(nch):
        p0 = f.tell()
        kind, = rd(f, '<i'); name = rs(f); sub, = rd(f, '<i'); f.read(1)
        assert sub == 0, "nested nodes not expected"
        if kind == 1:
            f.seek(64, 1)
            raw.append((name, None, f_bytes(f, p0)))
            continue
        cast, vis, transp = rd(f, '<3B')
        nv, = rd(f, '<i')
        vb = np.frombuffer(f.read(nv * 44), dtype='<f4').reshape(nv, 11)
        ni, = rd(f, '<i')
        I = np.frombuffer(f.read(ni * 2), dtype='<u2').astype(np.int64).reshape(-1, 3)
        mat, layer = rd(f, '<ii')
        lod = rd(f, '<2f')
        f.seek(16, 1)
        rend, = rd(f, '<B')
        key, num = number(name) if name[:1].isdigit() else (None, None)
        if key is not None:
            used.setdefault(key, set()).add(num)
        raw.append((name, dict(cast=cast, transp=transp, vb=vb, I=I, mat=mat, layer=layer, lod=lod, rend=rend, key=key),
                    f_bytes(f, p0)))
    tail = f.read()
    assert not tail, "trailing data"
    out_nodes = []
    for name, d, blob in raw:
        if d is None or d["key"] not in PHYS:
            out_nodes.append(blob)
            continue
        I, vb = d["I"], d["vb"]
        parts = list(K.split_spatial(I, vb[:, :3].astype(np.float64)))
        if len(parts) == 1:
            out_nodes.append(blob)
            continue
        n_split += 1
        for k, part in enumerate(parts):
            if k == 0:
                nm_ = name
            else:
                c = max(used[d["key"]]) + 1
                used[d["key"]].add(c)
                nm_ = "%02d%s" % (c % 100, d["key"]) + ("%03d" % (c // 100) if c >= 100 else "")
                n_new += 1
            Fp = I[part]
            uv_, loc = np.unique(Fp, return_inverse=True)
            V = vb[uv_]
            P = V[:, :3].astype(np.float64)
            lo, hi = P.min(0), P.max(0)
            cc = (lo + hi) / 2
            r = float(np.linalg.norm(P - cc, axis=1).max())
            o = io.BytesIO()
            o.write(struct.pack("<i", 2) + _s(nm_) + struct.pack("<iB", 0, 1))
            o.write(struct.pack("<3B", d["cast"], 1, d["transp"]))
            o.write(struct.pack("<i", len(V)))
            o.write(np.ascontiguousarray(V, dtype='<f4').tobytes())
            o.write(struct.pack("<i", Fp.size))
            o.write(loc.reshape(-1).astype("<u2").tobytes())
            o.write(struct.pack("<i", d["mat"]))
            o.write(struct.pack("<i2f3ff", d["layer"], d["lod"][0], d["lod"][1], float(cc[0]), float(cc[1]), float(cc[2]), r))
            o.write(struct.pack("<B", d["rend"]))
            out_nodes.append(o.getvalue())
    with open(dst, 'wb') as g:
        f.seek(0)
        g.write(f.read(nodes_start))
        g.write(struct.pack("<i", 1) + _s(root) + struct.pack("<i", len(out_nodes)) + act + mtx)
        for b in out_nodes:
            g.write(b)
    f.close()
    log("kn5 resplit: %d collision meshes cut, %d new pieces, %d nodes now" % (n_split, n_new, len(out_nodes)))
    return n_split, n_new


def f_bytes(f, p0):
    p1 = f.tell()
    f.seek(p0)
    b = f.read(p1 - p0)
    return b


def update_zip(zip_path, member, new_file):
    tmp = zip_path + ".tmp"
    with zipfile.ZipFile(zip_path) as zi, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for it in zi.infolist():
            if it.filename == member:
                zo.write(new_file, member)
            else:
                zo.writestr(it, zi.read(it.filename))
    os.replace(tmp, zip_path)


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    resplit(src, dst)
    if len(sys.argv) > 3:
        z = sys.argv[3]
        with zipfile.ZipFile(z) as zi:
            mem = [n for n in zi.namelist() if n.endswith(os.path.basename(src))][0]
        update_zip(z, mem, dst)
        print("zip updated:", z, mem)
