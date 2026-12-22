s=open("city.py",encoding="utf-8").read()
old='''            if main:                                                        # mast arm: one 6.3 m pole, arm over the lanes
                B.g.box("det_metal", (post[0], post[1], zg - 0.3), (0.2, 0.2, 6.6), uv_full=True)
                arm_end = pm - right * (half * 0.35)
                v = arm_end - post
                L = float(np.linalg.norm(v))
                if L > 0.5:
                    mid = (post + arm_end) / 2
                    B.g.box("det_metal", (mid[0], mid[1], zg + 5.85), (L, 0.12, 0.12), yaw=math.atan2(v[1], v[0]), uv_full=True)
                    _signal_head(B, arm_end, zg + 4.75, -t_in)
            else:
                B.g.box("det_metal", (post[0], post[1], zg - 0.3), (0.13, 0.13, 3.75), uv_full=True)
            _signal_head(B, post, zg + 2.35, -t_in, plate=main)
        if main:                                                            # the left post (a repeater by the median / far kerb)
            q = _post_at(B, pm - right * (half + 0.9) - t_in * 0.3) if w.get("oneway") else None
'''
new='''            # (Street View, Ajka Szabadsag ter 2026: grey posts of about 4 m with the heads on top, on the corners and
            # the islands - no mast arms over the road)
            B.g.box("det_metal", (post[0], post[1], zg - 0.3), (0.14, 0.14, 4.1 if main else 3.75), uv_full=True)
            _signal_head(B, post, zg + (2.75 if main else 2.35), -t_in, plate=main)
        if main:                                                            # the left post: on the island / far kerb
            q = _post_at(B, pm - right * (half + 0.9) - t_in * 0.3) if (w.get("oneway") or half >= 4.5) else None
'''
assert s.count(old)==1
s=s.replace(old,new)
s=s.replace('''    signal post on the right just behind the stop line (its foot off the asphalt), on the wide and main roads a mast arm
    with a head over the lanes and a second post on the left; at both ends of the zebra a pedestrian signal looking''','''    signal post on the right just behind the stop line (its foot off the asphalt), on the wide and main roads a taller
    post with a back plate and a second post on the left (island / far kerb); at both ends of the zebra a pedestrian signal looking''')
open("city.py","w",encoding="utf-8").write(s); print("ok")
