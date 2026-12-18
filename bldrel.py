"""
bldrel.py - buildings that OpenStreetMap holds as multipolygon relations (houses round a courtyard, houses drawn from shared
walls: Herend's Porcelanium, Veszprem's hospital, Tesco, OBI, the zoo). detail_build reads closed ways only, so up to v99 they
were missing or a Microsoft outline stood there. ways(elements) gives them as closed ways (id = BIG + relation id);
inside(ms_elements, ways) are the Microsoft outlines to drop there.
"""
BIG = 7_000_000_000_000


def _rings(ms):
    L = [[(p["lon"], p["lat"]) for p in m["geometry"] if p] for m in ms if m.get("geometry")]
    L = [l for l in L if len(l) > 1]
    same = lambda a, b: abs(a[0] - b[0]) < 2e-7 and abs(a[1] - b[1]) < 2e-7          # noqa: E731
    out = []
    while L:
        c = L.pop(0)
        while not (len(c) > 3 and same(c[0], c[-1])):
            for i, l in enumerate(L):
                if same(l[0], c[-1]):
                    c = c + l[1:]
                elif same(l[-1], c[-1]):
                    c = c + l[::-1][1:]
                else:
                    continue
                L.pop(i)
                break
            else:
                break
        if len(c) > 3 and same(c[0], c[-1]):
            out.append(c[:-1] + [c[0]])
    return out


def ways(elements):
    have = {e["id"] for e in elements if e.get("type") == "way" and (e.get("tags") or {}).get("building") not in (None, "no")}
    seen, out = {e["id"] for e in elements}, []
    for e in elements:
        t = e.get("tags") or {}
        if e.get("type") != "relation" or t.get("building") in (None, "no"):
            continue
        ms = [m for m in e.get("members") or () if m.get("role") in ("outer", "", None)]
        if any(m.get("ref") in have for m in ms):             # its outline is a building of its own already
            continue
        for k, r in enumerate(_rings(ms)):
            i = BIG + 100 * int(e["id"]) + k
            if i not in seen:
                seen.add(i)
                out.append(dict(type="way", id=i, tags={a: b for a, b in t.items() if a != "type"},
                                geometry=[dict(lon=a, lat=b) for a, b in r]))
    return out


def _in(x, y, R):
    c = False
    for (x0, y0), (x1, y1) in zip(R, R[1:]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) / (y1 - y0) * (x1 - x0):
            c = not c
    return c


def inside(ms, ws):
    """ids of the outlines in `ms` that stand on one of the relation buildings (its centre in theirs or theirs in its)"""
    R = [[(p["lon"], p["lat"]) for p in w["geometry"]] for w in ws]
    B = [(min(a for a, _ in r), min(b for _, b in r), max(a for a, _ in r), max(b for _, b in r)) for r in R]
    bad = set()
    for e in ms:
        g = [(p["lon"], p["lat"]) for p in e.get("geometry") or () if p]
        if len(g) < 3:
            continue
        x, y = sum(a for a, _ in g) / len(g), sum(b for _, b in g) / len(g)
        for r, b in zip(R, B):
            if b[0] - .002 < x < b[2] + .002 and b[1] - .002 < y < b[3] + .002:
                cx, cy = sum(a for a, _ in r) / len(r), sum(q for _, q in r) / len(r)
                if _in(x, y, r) or _in(cx, cy, g + [g[0]]) or any(_in(a, c, r) for a, c in g):
                    bad.add(e["id"])
                    break
    return bad
