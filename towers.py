"""radio / mobile-phone towers: a square steel lattice tapering up, platforms with panel antennas and dishes, a fenced
compound at its foot. trackcfg "radio_towers": [(lat, lon, height m)] (the driver's towers: the top of Csikolegelo,
the end of Tosok towards Kolontar) plus the OSM man_made=mast / tower nodes with communication tags in the area.
  build(B, towers)   towers: [(x, y, height)] local"""
import math

import numpy as np


def _leg_xy(c, half, ang):
    return np.array([c[0] + math.cos(ang) * half - math.sin(ang) * half, c[1] + math.sin(ang) * half + math.cos(ang) * half])


def tower(B, x, y, h=42.0, rot=0.0):
    z0 = B.ground(float(x), float(y))
    c = np.array([x, y], float)
    hb, ht = max(2.2, h * 0.055), 0.55                       # half width at the foot / at the top
    corners = lambda zz: [np.array([c[0] + sx * w, c[1] + sy * w]) @ np.eye(2)
                          for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))
                          for w in [hb + (ht - hb) * min(zz / (h * 0.85), 1.0)]]
    R = np.array([[math.cos(rot), -math.sin(rot)], [math.sin(rot), math.cos(rot)]])

    def P(zz):
        return [c + R @ (q - c) for q in corners(zz)]
    nseg = max(6, int(h / 4.0))
    zs = np.linspace(0.0, h, nseg + 1)
    # legs
    for k in range(4):
        pts = [(P(z)[k][0], P(z)[k][1], z0 + z) for z in zs]
        B.g.tube("det_metal", pts, 0.09, sides=4)
    # horizontals and X bracing on every face
    for i in range(nseg):
        a, b = P(zs[i]), P(zs[i + 1])
        for k in range(4):
            k2 = (k + 1) % 4
            B.g.tube("det_metal", [(a[k][0], a[k][1], z0 + zs[i]), (a[k2][0], a[k2][1], z0 + zs[i])], 0.035, sides=3)
            B.g.tube("det_metal", [(a[k][0], a[k][1], z0 + zs[i]), (b[k2][0], b[k2][1], z0 + zs[i + 1])], 0.025, sides=3)
            B.g.tube("det_metal", [(a[k2][0], a[k2][1], z0 + zs[i]), (b[k][0], b[k][1], z0 + zs[i + 1])], 0.025, sides=3)
    # platforms with panel antennas (top) and a dish level
    for zp, n_ant in ((h - 1.5, 3), (h - 7.0, 3)):
        q = P(zp)
        cc = np.mean(q, axis=0)
        r_ = float(np.hypot(*(q[0] - cc))) + 0.8
        B.g.box("det_metal", (cc[0], cc[1], z0 + zp - 0.1), (2 * r_, 2 * r_, 0.12), yaw=rot)
        for j in range(n_ant):
            an = rot + j * 2 * math.pi / n_ant
            px, py = cc[0] + math.cos(an) * (r_ + 0.15), cc[1] + math.sin(an) * (r_ + 0.15)
            B.g.box("det_concrete", (px, py, z0 + zp + 0.1), (0.32, 0.14, 2.4), yaw=an)
    zd = h * 0.62
    q = P(zd)
    cc = np.mean(q, axis=0)
    for j in range(2):
        an = rot + 0.7 + j * 2.1
        px, py = cc[0] + math.cos(an) * 1.2, cc[1] + math.sin(an) * 1.2
        B.g.box("det_concrete", (px, py, z0 + zd), (0.15, 0.9, 0.9), yaw=an)
    # lightning rod, the red obstruction light on top (flashes: ext_config) and one half way up
    B.g.tube("det_metal", [(c[0], c[1], z0 + h), (c[0], c[1], z0 + h + 3.0)], 0.04, sides=3)
    B.g.box("det_beacon_red", (c[0], c[1], z0 + h + 3.0), (0.6, 0.6, 0.5))
    qm = P(h * 0.5)[0]
    B.g.box("det_beacon_red", (qm[0], qm[1], z0 + h * 0.5), (0.35, 0.35, 0.3))
    # the compound: concrete pad, a cabinet, a mesh fence
    B.g.box("det_concrete", (c[0], c[1], z0 - 0.25), (2 * hb + 5.0, 2 * hb + 5.0, 0.4), yaw=rot, group="phys")
    B.g.box("det_concrete", (c[0] + hb + 1.4, c[1], z0 + 0.15), (1.2, 2.2, 1.9), yaw=rot)
    f = hb + 3.0
    fc = [c + R @ np.array([sx * f, sy * f]) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for k in range(4):
        a, b = fc[k], fc[(k + 1) % 4]
        za, zb = B.ground(float(a[0]), float(a[1])), B.ground(float(b[0]), float(b[1]))
        L = float(np.hypot(*(b - a)))
        B.g.quad("det_fence_mesh",
                 (a[0], a[1], za), (b[0], b[1], zb), (b[0], b[1], zb + 2.0), (a[0], a[1], za + 2.0),
                 uv=((0, 0), (L / 2.0, 0), (L / 2.0, 1), (0, 1)), double=True)
        for p, zz in ((a, za),):
            B.g.tube("det_metal", [(p[0], p[1], zz - 0.2), (p[0], p[1], zz + 2.05)], 0.04, sides=4)


def concrete(B, x, y, h=133.0):
    """a reinforced-concrete telecom tower: tapering shaft, a cabin with antennas two thirds up, a mast on top"""
    z0 = B.ground(float(x), float(y))
    hs = h * 0.78
    n = 16
    for k in range(n):
        za, zb = z0 + hs * k / n, z0 + hs * (k + 1) / n
        ra, rb = 4.0 - 2.2 * k / n, 4.0 - 2.2 * (k + 1) / n
        ring = [(math.cos(t), math.sin(t)) for t in np.linspace(0, 2 * math.pi, 13)]
        for (c0, s0), (c1, s1) in zip(ring[:-1], ring[1:]):
            B.g.quad("det_concrete", (x + c0 * ra, y + s0 * ra, za), (x + c1 * ra, y + s1 * ra, za),
                     (x + c1 * rb, y + s1 * rb, zb), (x + c0 * rb, y + s0 * rb, zb), uv=((0, 0), (1, 0), (1, 1), (0, 1)))
    zc = z0 + hs * 0.72
    B.g.box("det_concrete", (x, y, zc), (9.0, 9.0, 4.5))
    B.g.box("det_metal", (x, y, zc + 4.5), (10.0, 10.0, 0.3))
    B.g.tube("det_metal", [(x, y, z0 + hs), (x, y, z0 + h)], 0.5, sides=6)
    B.g.box("det_beacon_red", (x, y, z0 + h), (0.8, 0.8, 0.6))
    B.g.box("det_beacon_red", (x + 1.9, y, z0 + hs - 0.5), (0.5, 0.5, 0.4))


def build(B, towers, log=print):
    n = 0
    for tw_ in towers:
        x, y, h = tw_[:3]
        try:
            if len(tw_) > 3 and tw_[3] == "concrete":
                concrete(B, x, y, h)
                n += 1
                continue
            tower(B, x, y, h, rot=0.0)
            n += 1
        except Exception as e:  # noqa
            log("towers: one skipped:", e)
    B.notes["radio_towers"] = n


def collect(elements, to_local, cfg_towers=(), radius_m=None):
    """[(x, y, h)]: the configured towers and the OSM communication masts / towers"""
    out = []
    for ct_ in cfg_towers or ():
        la, lo, h = ct_[:3]
        x, y = to_local(np.array([lo]), np.array([la]))
        out.append((float(np.ravel(x)[0]), float(np.ravel(y)[0]), float(h)) + tuple(ct_[3:]))
    for e in elements or ():
        t = e.get("tags", {})
        if e.get("type") != "node" or t.get("man_made") not in ("mast", "tower"):
            continue
        if t.get("tower:type") in ("bell_tower", "observation", "overflow", "cooling", "lighting") and                 not t.get("communication:mobile_phone"):
            continue
        if not (t.get("communication:mobile_phone") or t.get("tower:type") == "communication" or t.get("man_made") == "mast"):
            continue
        x, y = to_local(np.array([e["lon"]]), np.array([e["lat"]]))
        x, y = float(np.ravel(x)[0]), float(np.ravel(y)[0])
        if any(math.hypot(x - o_[0], y - o_[1]) < 15.0 for o_ in out):
            continue
        try:
            h = float(str(t.get("height", "")).split()[0])
        except (ValueError, IndexError):
            h = 36.0
        out.append((x, y, h))
    return out
