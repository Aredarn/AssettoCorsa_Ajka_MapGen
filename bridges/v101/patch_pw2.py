f="town_extras.py"; s=open(f,encoding="utf8").read()
old='''        att = []
        for k in range(len(P)):
            i, d = B.nearest(float(P[k, 0]), float(P[k, 1]))
            if d > FAR_REACH or d < B.hw + 6.0:
                att.append(None)
                continue
            a_, b_ = P[max(k - 1, 0)], P[min(k + 1, len(P) - 1)]
            B.g.far = True
            att.append(pylon(B, P[k], math.atan2(b_[1] - a_[1], b_[0] - a_[0])))
            B.g.far = False
            n_t += 1
        for k in range(len(P) - 1):
            if att[k] is None or att[k + 1] is None:
                continue
            span = float(np.hypot(*(P[k + 1] - P[k])))
            if span > 520.0:
                continue'''
new='''        # v101 (the driver: "the poles are not joined up"): a tower by the road is moved off it (it was left out, and the
        # line broke at every road it crossed); on this region's own ground every tower stands, however far from the
        # loop (the terrain is no longer 800 m wide); a tower two OSM ways share is built once; spans up to 700 m.
        att = []
        P = P.copy()
        for k in range(len(P)):
            key = (int(round(P[k, 0])), int(round(P[k, 1])))
            if key in _PYL:
                att.append(_PYL[key])
                continue
            i, d = B.nearest(float(P[k, 0]), float(P[k, 1]))
            if has_g is not None:
                if not has_g(float(P[k, 0]), float(P[k, 1])):
                    att.append(None)
                    continue
            elif d > FAR_REACH:
                att.append(None)
                continue
            if d < B.hw + 6.0:
                sd = 1.0 if (P[k, 0] - B.cx[i]) * B.nx[i] + (P[k, 1] - B.cy[i]) * B.ny[i] >= 0 else -1.0
                P[k] = (B.cx[i] + B.nx[i] * sd * (B.hw_at(i) + 6.5), B.cy[i] + B.ny[i] * sd * (B.hw_at(i) + 6.5))
            if hasattr(B, "off_asphalt"):
                P[k] = B.off_asphalt(float(P[k, 0]), float(P[k, 1]), 4.0)
            a_, b_ = P[max(k - 1, 0)], P[min(k + 1, len(P) - 1)]
            B.g.far = True
            _PYL[key] = pylon(B, P[k], math.atan2(b_[1] - a_[1], b_[0] - a_[0]))
            att.append(_PYL[key])
            B.g.far = False
            n_t += 1
        for k in range(len(P) - 1):
            if att[k] is None or att[k + 1] is None:
                continue
            span = float(np.hypot(*(P[k + 1] - P[k])))
            if span > 700.0:
                continue'''
assert s.count(old)==1; s=s.replace(old,new)
old2='''def power_lines(B, area_elements, to_local):
    n_t = n_s = 0
'''
new2='''def power_lines(B, area_elements, to_local):
    n_t = n_s = 0
    _PYL = {}                                                 # (x, y) rounded -> the tower's wire ends
    has_g = B.c.get("has_ground") if isinstance(getattr(B, "c", None), dict) else None
'''
assert s.count(old2)==1; s=s.replace(old2,new2)
open(f,"w",encoding="utf8").write(s); print("ok")
