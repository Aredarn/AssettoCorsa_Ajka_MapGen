s=open("town_extras.py",encoding="utf-8").read()
old='''def power_lines(B, area_elements, to_local):
    n_t = n_s = 0
    _PYL = {}                                                 # (x, y) rounded -> the tower's wire ends
    has_g = B.c.get("has_ground") if isinstance(getattr(B, "c", None), dict) else None
    for e in area_elements:
        t = e.get("tags", {})
        if e["type"] != "way" or t.get("power") != "line":
            continue
        P = _line(e, to_local)
        if P is None:
            continue
'''
new='''def portal(B, p, yaw, h=12.0, half=5.5):
    """a substation's line portal (OSM power=portal): two lattice legs across the line, a beam on top"""
    x, y = p
    zg = B.ground(x, y) - 0.3
    ca, sa = math.cos(yaw), math.sin(yaw)

    def W(u, v, z):
        return (x + u * ca - v * sa, y + u * sa + v * ca, zg + z)
    for sv in (-1, 1):
        for su in (-1, 1):
            B.g.tube("det_metal", [W(su * 0.7, sv * half - 0.0, 0), W(su * 0.35, sv * half, h)], 0.07, sides=4)
        B.g.tube("det_metal", [W(-0.6, sv * half, 0.3), W(0.5, sv * half, h * 0.33), W(-0.45, sv * half, h * 0.66),
                               W(0.35, sv * half, h - 0.2)], 0.045, sides=3)
    for dz in (0.0, -0.9):
        B.g.tube("det_metal", [W(0, -half - 0.3, h + dz), W(0, half + 0.3, h + dz)], 0.08, sides=4)
    B.g.tube("det_metal", [W(0, -half, h), W(0, -half * 0.5, h - 0.9), W(0, 0, h), W(0, half * 0.5, h - 0.9), W(0, half, h)], 0.04, sides=3)
    ends = []
    for v in (-3.2, 0.0, 3.2):                                # the insulator strings under the beam
        B.g.box("det_concrete", W(0, v, h - 2.6), (0.28, 0.28, 1.7), yaw=yaw)
        ends.append(W(0, v, h - 2.6))
    return ends + [W(0, 0, h + 0.1)]


def bus_support(B, p, yaw, h=7.0):
    """a point of a substation's wiring with no tower (OSM: an untagged node inside power=substation): three insulator
    posts on a low steel frame"""
    x, y = p
    zg = B.ground(x, y) - 0.2
    ca, sa = math.cos(yaw), math.sin(yaw)

    def W(u, v, z):
        return (x + u * ca - v * sa, y + u * sa + v * ca, zg + z)
    ends = []
    for v in (-2.6, 0.0, 2.6):
        B.g.box("det_metal", W(0, v, 0), (0.3, 0.3, h - 1.8), yaw=yaw, tile=2.0)
        B.g.box("det_concrete", W(0, v, h - 1.8), (0.22, 0.22, 1.6), yaw=yaw)
        ends.append(W(0, v, h - 0.2))
    B.g.box("det_metal", W(0, 0, h - 2.2), (0.2, 5.6, 0.25), yaw=yaw)
    return ends + [W(0, 0, h - 0.2)]


def transformer(B, p, yaw):
    """a main transformer (OSM power=transformer): tank, radiators, conservator, three bushings, a concrete pad"""
    x, y = p
    zg = B.ground(x, y)
    ca, sa = math.cos(yaw), math.sin(yaw)

    def W(u, v, z):
        return (x + u * ca - v * sa, y + u * sa + v * ca, zg + z)
    B.g.box("det_concrete", W(0, 0, -0.3), (9.0, 7.0, 0.5), yaw=yaw, group="phys")
    B.g.box("det_clad_grey", W(0, 0, 0.2), (5.2, 3.2, 3.6), yaw=yaw, group="phys")
    for sv in (-1, 1):
        for k in range(5):
            B.g.box("det_clad_grey", W(-2.0 + k * 1.0, sv * 2.25, 0.6), (0.12, 1.3, 2.8), yaw=yaw)
    B.g.box("det_clad_grey", W(-1.6, 0, 4.2), (1.0, 3.0, 0.9), yaw=yaw)
    ends = []
    for v in (-1.0, 0.0, 1.0):
        B.g.box("det_concrete", W(1.2, v, 3.8), (0.25, 0.25, 1.9), yaw=yaw)
        ends.append(W(1.2, v, 5.6))
    return ends + [W(1.2, 0, 5.6)]


def power_lines(B, area_elements, to_local):
    n_t = n_s = 0
    _PYL = {}                                                 # (x, y) rounded -> the tower's wire ends
    has_g = B.c.get("has_ground") if isinstance(getattr(B, "c", None), dict) else None
    # v101 (the plant by Gyar utca): inside a substation OSM draws the wiring as short ways between portals,
    # transformers and untagged points - each of those got a 27 m lattice tower; now a portal is a portal, a
    # transformer a transformer, and an untagged point there a low insulator frame
    ntag = {e["id"]: e["tags"] for e in area_elements if e["type"] == "node" and e.get("tags", {}).get("power")}
    subs = []
    for e in area_elements:
        if e["type"] == "way" and e.get("tags", {}).get("power") == "substation":
            Q = _line(e, to_local)
            if Q is not None and len(Q) >= 4:
                subs.append(Q)
    n_kind = dict(portal=0, transformer=0, bus=0)

    def in_sub(q):
        return any(DB.point_in_poly(float(q[0]), float(q[1]), Q) for Q in subs if (Q.min(0) - 3 <= q).all() and (q <= Q.max(0) + 3).all())
    for e in area_elements:
        t = e.get("tags", {})
        if e["type"] != "way" or t.get("power") != "line":
            continue
        P = _line(e, to_local)
        if P is None:
            continue
        ids = list(e.get("nodes") or ())
        if len(ids) != len(P):
            ids = [None] * len(P)
'''
assert old in s
s=s.replace(old,new)
old2='''            a_, b_ = P[max(k - 1, 0)], P[min(k + 1, len(P) - 1)]
            B.g.far = True
            _PYL[key] = pylon(B, P[k], math.atan2(b_[1] - a_[1], b_[0] - a_[0]))
            att.append(_PYL[key])
            B.g.far = False
            n_t += 1
'''
new2='''            a_, b_ = P[max(k - 1, 0)], P[min(k + 1, len(P) - 1)]
            yaw_ = math.atan2(b_[1] - a_[1], b_[0] - a_[0])
            pk_ = ntag.get(ids[k], {}).get("power")
            B.g.far = True
            if pk_ == "portal":
                _PYL[key] = portal(B, P[k], yaw_)
                n_kind["portal"] += 1
            elif pk_ == "transformer":
                _PYL[key] = transformer(B, P[k], yaw_)
                n_kind["transformer"] += 1
            elif pk_ != "tower" and subs and in_sub(P[k]):
                _PYL[key] = bus_support(B, P[k], yaw_)
                n_kind["bus"] += 1
            else:
                _PYL[key] = pylon(B, P[k], yaw_)
                n_t += 1
            att.append(_PYL[key])
            B.g.far = False
'''
assert old2 in s
s=s.replace(old2,new2)
old3='''    B.notes["pylons"] = n_t
    B.notes["hv_spans"] = n_s
'''
new3='''    B.notes["pylons"] = n_t
    B.notes["hv_spans"] = n_s
    for k_, v_ in n_kind.items():
        B.notes["substation_" + k_] = v_
'''
assert old3 in s
s=s.replace(old3,new3)
open("town_extras.py","w",encoding="utf-8").write(s); print("ok")
