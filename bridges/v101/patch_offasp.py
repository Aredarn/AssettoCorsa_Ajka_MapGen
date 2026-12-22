s=open("detail_build.py",encoding="utf-8").read()
old='''            px, py = cx + tx * u + nx * sg * (hw + clear), cy + ty * u + ny * sg * (hw + clear)
        return px, py
'''
new='''            px, py = cx + tx * u + nx * sg * (hw + clear), cy + ty * u + ny * sg * (hw + clear)
        # v101 (the driver: lamps and poles on the road at Ajka's junctions): the street strips do not know the
        # junctions' widened corners, turn lanes and pads - the network's own field does (< 0 on its asphalt)
        if self.S is not None and self.S.get("net"):
            import roadnet as RN_
            e = 0.6
            for _ in range(5):
                f = float(RN_.field_at(self.S, np.array([[px, py]]))[0])
                if f >= clear - 0.05:
                    break
                F = RN_.field_at(self.S, np.array([[px + e, py], [px - e, py], [px, py + e], [px, py - e]]))
                gx, gy = (F[0] - F[1]) / (2 * e), (F[2] - F[3]) / (2 * e)
                gn = math.hypot(gx, gy)
                if gn < 1e-3:
                    break
                mv = min((clear - f) / max(gn, 0.5) + 0.1, 15.0)
                px, py = px + gx / gn * mv, py + gy / gn * mv
                self.notes["posts_off_junction_asphalt"] = self.notes.get("posts_off_junction_asphalt", 0) + (1 if _ == 0 else 0)
        return px, py
'''
assert s.count(old)==1
s=s.replace(old,new)
open("detail_build.py","w",encoding="utf-8").write(s); print("ok")
