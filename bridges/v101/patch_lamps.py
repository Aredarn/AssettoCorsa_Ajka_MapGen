s=open("detail_build.py",encoding="utf-8").read()
old='''            side = 1.0 if (i // k) % 2 == 0 else -1.0
            lat = side * (self.hw + 2.6)
            px, py = self.cx[i] + self.nx[i] * lat, self.cy[i] + self.ny[i] * lat
            z = self.ground(px, py)
            yaw = math.atan2(self.ny[i], self.nx[i])
            self.g.box("det_metal", (px, py, z - 0.3), (0.16, 0.16, 8.3), yaw=yaw, uv_full=True)'''
new='''            side = 1.0 if (i // k) % 2 == 0 else -1.0
            lat = side * (self.hw_at(i) + 2.6)
            px, py = self.cx[i] + self.nx[i] * lat, self.cy[i] + self.ny[i] * lat
            px, py = self.off_asphalt(px, py, 1.0)                    # v101: not on a side street's mouth
            q_ = self.out_of_buildings(px, py)
            if q_ is None:
                continue
            px, py = q_
            z = self.ground(px, py)
            yaw = math.atan2(self.ny[i], self.nx[i])
            self.g.box("det_metal", (px, py, z - 0.3), (0.16, 0.16, 8.3), yaw=yaw, uv_full=True)'''
assert s.count(old)==1
s=s.replace(old,new)
open("detail_build.py","w",encoding="utf-8").write(s); print("ok")
