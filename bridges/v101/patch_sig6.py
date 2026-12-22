s=open("city.py",encoding="utf-8").read()
old='''            # (Street View, Ajka Szabadsag ter 2026: grey posts of about 4 m with the heads on top, on the corners and
            # the islands - no mast arms over the road)
            B.g.box("det_metal", (post[0], post[1], zg - 0.3), (0.14, 0.14, 4.1 if main else 3.75), uv_full=True)
            _signal_head(B, post, zg + (2.75 if main else 2.35), -t_in, plate=main)
'''
new='''            # Street View 2026: at Szabadsag ter (secondary roads) grey posts of about 4 m with the heads on top, on
            # the corners and the islands; where road 8 meets Fo ut (primary, 3 lanes) 7 m poles with an arm over the
            # lanes and a head over each lane, one more head on the pole
            arm = w["cls"] in ("trunk", "primary", "trunk_link", "primary_link") or int(w.get("lanes") or 0) >= 3
            if arm:
                B.g.box("det_metal", (post[0], post[1], zg - 0.3), (0.22, 0.22, 7.3), uv_full=True)
                arm_end = pm - right * (half * 0.55)
                v = arm_end - post
                L = float(np.linalg.norm(v))
                if L > 0.5:
                    mid = (post + arm_end) / 2
                    B.g.box("det_metal", (mid[0], mid[1], zg + 6.55), (L, 0.14, 0.14), yaw=math.atan2(v[1], v[0]), uv_full=True)
                    for f in (0.45, 0.9):
                        _signal_head(B, post + v * f, zg + 5.45, -t_in)
            else:
                B.g.box("det_metal", (post[0], post[1], zg - 0.3), (0.14, 0.14, 4.1 if main else 3.75), uv_full=True)
            _signal_head(B, post, zg + (2.75 if main or arm else 2.35), -t_in, plate=main or arm)
'''
assert s.count(old)==1
s=s.replace(old,new)
open("city.py","w",encoding="utf-8").write(s); print("ok")
