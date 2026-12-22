s=open("town_extras.py",encoding="utf-8").read()
old='''        for k in range(len(P) - 1):
            if att[k] is None or att[k + 1] is None:
                continue
            span = float(np.hypot(*(P[k + 1] - P[k])))
            if span > 700.0:
                continue
            A, C = att[k], att[k + 1]'''
new='''        for k in range(len(P) - 1):
            if (att[k] is None) != (att[k + 1] is None) and has_g is not None:
                # v101: the span over a region seam was left out by both regions (a line ended in the air at the
                # seam); the region with the smaller tower key builds it, to where the other region's tower's arms are
                # (that tower computed here without drawing it; not if that region moves it off a road)
                mine_k, other_k = (k, k + 1) if att[k] is not None else (k + 1, k)
                key_m = (int(round(P0[mine_k, 0])), int(round(P0[mine_k, 1])))
                key_o = (int(round(P0[other_k, 0])), int(round(P0[other_k, 1])))
                i_, d_ = B.nearest(float(P0[other_k, 0]), float(P0[other_k, 1]))
                if key_m < key_o and d_ >= B.hw + 6.0 and not other_k in seam_done:
                    a_, b_ = P0[max(other_k - 1, 0)], P0[min(other_k + 1, len(P0) - 1)]
                    yaw_ = math.atan2(b_[1] - a_[1], b_[0] - a_[0])
                    g_ = B.g
                    B.g = _NoDraw()
                    try:
                        pk_ = ntag.get(ids[other_k], {}).get("power")
                        att[other_k] = (portal if pk_ == "portal" else pylon)(B, P0[other_k], yaw_)
                    finally:
                        B.g = g_
                    seam_done.add(other_k)
                    B.notes["hv_spans_over_a_seam"] = B.notes.get("hv_spans_over_a_seam", 0) + 1
            if att[k] is None or att[k + 1] is None:
                continue
            span = float(np.hypot(*(P[k + 1] - P[k])))
            if span > 700.0:
                continue
            A, C = att[k], att[k + 1]'''
assert s.count(old)==1; s=s.replace(old,new)
old2='''        att = []
        P = P.copy()
        for k in range(len(P)):'''
new2='''        att = []
        P0 = P.copy()
        P = P.copy()
        seam_done = set()
        for k in range(len(P)):'''
assert s.count(old2)==1; s=s.replace(old2,new2)
old3='''def portal(B, p, yaw, h=12.0, half=5.5):'''
new3='''class _NoDraw:
    """a geometry sink: a tower's arm ends computed without drawing it (v101, spans over a region seam)"""
    far = False

    def __getattr__(self, name):
        return lambda *a, **k: None


def portal(B, p, yaw, h=12.0, half=5.5):'''
assert s.count(old3)==1; s=s.replace(old3,new3)
open("town_extras.py","w",encoding="utf-8").write(s); print("ok")
