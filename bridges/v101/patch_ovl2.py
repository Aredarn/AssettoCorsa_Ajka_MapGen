f="detail_build.py"; s=open(f,encoding="utf8").read()
old='''            elif v.startswith("object--street-light"):
                qx, qy = self.off_asphalt(px, py, 1.2)
                z = self.ground(qx, qy)'''
new='''            elif v.startswith("object--street-light"):
                qx, qy = self.off_asphalt(px, py, 1.2)
                q_ = self.out_of_buildings(qx, qy)                    # v101: never inside a house
                if q_ is None:
                    self.notes["mly_in_building_dropped"] = self.notes.get("mly_in_building_dropped", 0) + 1
                    continue
                qx, qy = q_
                z = self.ground(qx, qy)'''
assert s.count(old)==1; s=s.replace(old,new)
old='''            elif value.startswith("object--street-light"):
                vx, vy = self.cx[i] - px, self.cy[i] - py'''
new='''            elif value.startswith("object--street-light"):
                q_ = self.out_of_buildings(px, py)                    # v101: never inside a house
                if q_ is None:
                    self.notes["mly_in_building_dropped"] = self.notes.get("mly_in_building_dropped", 0) + 1
                    continue
                px, py = q_
                z = self.ground(px, py)
                vx, vy = self.cx[i] - px, self.cy[i] - py'''
assert s.count(old)==1; s=s.replace(old,new)
# Mapillary poles too (they are joined later; a pole inside a house is dropped there)
old='''        for x, y, yaw in Q:
            if len(osm) and np.min(np.hypot(osm[:, 0] - x, osm[:, 1] - y)) < 12.0:
                continue'''
new='''        for x, y, yaw in Q:
            if len(osm) and np.min(np.hypot(osm[:, 0] - x, osm[:, 1] - y)) < 12.0:
                continue
            q_ = self.out_of_buildings(x, y)                          # (never inside a house)
            if q_ is None:
                continue
            x, y = q_'''
assert s.count(old)==1; s=s.replace(old,new)
open(f,"w",encoding="utf8").write(s)
f="city.py"; s=open(f,encoding="utf8").read()
old='''    p = _off_net(B, p)
    if p is None:
        return
    zg = B.ground(float(p[0]), float(p[1]))
    if post:'''
new='''    p = _off_net(B, p)
    if p is None:
        return
    if hasattr(B, "out_of_buildings"):                     # v101: no sign inside a house (the driver: things overlap)
        q_ = B.out_of_buildings(float(p[0]), float(p[1]))
        if q_ is None:
            B.notes["signs_in_building_dropped"] = B.notes.get("signs_in_building_dropped", 0) + 1
            return
        p = np.array(q_, float)
    zg = B.ground(float(p[0]), float(p[1]))
    if post:'''
assert s.count(old)==1; s=s.replace(old,new)
old='''def _post_at(B, q, clear=0.6):
    """a post's foot: off every road surface (loop, streets); None where there is no room"""
    if hasattr(B, "off_asphalt"):
        q = np.array(B.off_asphalt(float(q[0]), float(q[1]), clear))
    return _off_net(B, q)'''
new='''def _post_at(B, q, clear=0.6):
    """a post's foot: off every road surface (loop, streets) and out of the houses; None where there is no room"""
    if hasattr(B, "off_asphalt"):
        q = np.array(B.off_asphalt(float(q[0]), float(q[1]), clear))
    q = _off_net(B, q)
    if q is not None and hasattr(B, "out_of_buildings"):
        q_ = B.out_of_buildings(float(q[0]), float(q[1]))
        q = None if q_ is None else np.array(q_, float)
    return q'''
assert s.count(old)==1; s=s.replace(old,new)
open(f,"w",encoding="utf8").write(s); print("ok")
