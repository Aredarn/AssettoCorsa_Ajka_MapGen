f="detail_build.py"; s=open(f,encoding="utf8").read()
old='''            if any(math.hypot(x - q[0], y - q[1]) < 8.0 for q in keep[-40:]):
                continue                                               # (the same pole seen from two photos)
            keep.append((x, y, yaw))
        if not keep:'''
new='''            keep.append((x, y, yaw))
        # the same pole seen from several photos (the detections scatter 5-15 m): one pole at their mean
        grp, used_ = [], [False] * len(keep)
        for i in range(len(keep)):
            if used_[i]:
                continue
            m_ = [j for j in range(i, len(keep)) if not used_[j] and math.hypot(keep[j][0] - keep[i][0], keep[j][1] - keep[i][1]) < 12.0]
            for j in m_:
                used_[j] = True
            grp.append((float(np.mean([keep[j][0] for j in m_])), float(np.mean([keep[j][1] for j in m_])), keep[i][2]))
        keep = grp
        if not keep:'''
assert s.count(old)==1; s=s.replace(old,new)
open(f,"w",encoding="utf8").write(s); print("ok")
