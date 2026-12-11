"""bld_tex.py (v92) - the building atlas det_bld (2048 px, 8 x 8 cells of 256 px, all drawn here): see bld.py"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw

from bld import CELLS, SW, SWN, PX, NC

S = 512                                                              # each cell is drawn at twice its size
DARK = lambda c, k: tuple(max(0, min(255, int(q * k))) for q in c)   # noqa: E731


class Cell:
    def __init__(self, rng):
        self.im = Image.new("RGB", (S, S), (200, 196, 188))
        self.d = ImageDraw.Draw(self.im)
        self.rng = rng

    def rect(self, x0, y0, x1, y1, c, o=None, w=1):
        self.d.rectangle((x0, y0, x1, y1), fill=c, outline=o, width=w)

    def noise(self, k, scale=32):
        a = np.asarray(self.im, np.float32)
        n = np.asarray(Image.fromarray((self.rng.random((scale, scale)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC), np.float32) / 255 - .5
        a = a * (1 + 2 * k * n)[..., None] * (1 + .03 * (self.rng.random((S, S, 1)) - .5))
        return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

    def glass(self, x0, y0, x1, y1, curtain=None, dark=1.0):
        w, h = int(x1 - x0), int(y1 - y0)
        yy, xx = np.mgrid[0:h, 0:w] / np.array([h, w])[:, None, None]
        g = (np.array([96, 116, 134]) * (1 - yy[..., None]) ** 1.3 + np.array([34, 40, 46]) * yy[..., None]) * dark      # sky above, dark room below
        g += (34 * np.exp(-((xx - yy * .5 - .2) / .12) ** 2))[..., None]
        if curtain:
            fold = (200 + 22 * np.sin(xx * 70))[..., None] * np.array([1, .99, .95]) * (.45 + .25 * (1 - yy[..., None]))
            g = np.where((np.abs(xx - .5) > curtain)[..., None], fold, g)
        self.im.paste(Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)), (int(x0), int(y0)))
        self.d.line((x0, y0, x1, y0), fill=(20, 22, 24), width=9)                # the frame's shadow on the glass
        self.d.line((x0, y0, x0, y1), fill=(26, 28, 30), width=5)

    def window(self, plaster=(236, 233, 226), frame=(246, 246, 242), cols=2, transom=0, shutter=0.0, curtain=.36, border=34, louvres=None, split=None, dark=1.0):
        d = self.d
        self.rect(0, 0, S, S, plaster)
        d.rectangle((8, 8, S - 9, S - 9), outline=DARK(plaster, .9), width=3)
        x0, x1, y0, y1 = border, S - border, border, S - border
        if louvres:                                                  # open louvred shutters either side
            w = 88
            for a0 in (6, S - 6 - w):
                self.rect(a0, border - 8, a0 + w, S - border + 4, louvres, DARK(louvres, .6), 8)
                for y in range(border + 14, S - border - 10, 15):
                    d.line((a0 + 12, y, a0 + w - 12, y), fill=DARK(louvres, .62), width=5)
            x0, x1 = 6 + w + 10, S - 6 - w - 10
        self.rect(x0 - 6, y0 - 8, x1 + 6, y1 + 4, DARK(plaster, .55))            # the reveal, in shade
        self.rect(x0 + 2, y0 + 8, x1 - 2, y1, frame)
        xs = x0 + 2 + (x1 - x0 - 4) * (np.linspace(0, 1, cols + 1) if split is None else np.array([0] + list(split) + [1]))
        yt = y0 + 8 + ((y1 - y0) * transom if transom else 0)
        for a, b in zip(xs[:-1], xs[1:]):
            self.glass(a + 18, yt + 18, b - 18, y1 - 22, curtain, dark)
            if transom:
                self.glass(a + 18, y0 + 24, b - 18, yt - 10, None, dark)
            d.rectangle((a + 4, yt + 4, b - 4, y1 - 6), outline=DARK(frame, .82), width=3)
        for a in xs[1:-1]:
            self.rect(a - 3, (yt + y1) / 2 - 16, a + 3, (yt + y1) / 2 + 16, (150, 150, 150))
        if shutter:
            ys = y0 + 4 + (y1 - y0) * shutter
            self.rect(x0 + 2, y0 + 2, x1 - 2, ys, (206, 198, 180))
            for y in range(int(y0 + 6), int(ys), 13):
                d.line((x0 + 2, y, x1 - 2, y), fill=(160, 152, 134), width=4)
            d.line((x0 + 2, ys + 3, x1 - 2, ys + 3), fill=(40, 40, 40), width=6)
        self.rect(x0 - 14, y1, x1 + 14, S - 8, (196, 190, 178))
        d.line((x0 - 14, S - 8, x1 + 14, S - 8), fill=(120, 116, 108), width=5)

    def door(self, col, glassy=None, panels=((40, 60, 472, 220), (40, 270, 472, 470)), leafs=1):
        self.rect(0, 0, S, S, (236, 233, 226))
        self.rect(26, 18, S - 26, S, DARK(col, .45))
        self.rect(36, 28, S - 36, S, col)
        for k in range(leafs):
            xa, xb = 36 + k * (S - 72) / leafs, 36 + (k + 1) * (S - 72) / leafs
            f = lambda t: xa + (xb - xa) * t / 512                      # noqa: E731
            for x0, y0, x1, y1 in panels:
                self.d.rectangle((f(x0) + 10, y0, f(x1) - 10, y1), outline=DARK(col, .62), width=8)
                self.d.line((f(x0) + 10, y1, f(x1) - 10, y1), fill=DARK(col, 1.25), width=4)
            if glassy:
                self.glass(f(glassy[0]), glassy[1], f(glassy[2]), glassy[3])
            if k:
                self.d.line((xa, 28, xa, S), fill=DARK(col, .5), width=7)
            hx = f(440) if k == 0 else f(60)
            self.rect(hx - 5, 262, hx + 5, 310, (200, 198, 190))

    def garage(self, col, win=False):
        self.rect(0, 0, S, S, (226, 222, 214))
        self.rect(20, 14, S - 20, S, DARK(col, .4))
        self.rect(28, 26, S - 28, S, col)
        for k in range(1, 5):
            y = 26 + k * (S - 26) // 5
            self.d.line((28, y, S - 28, y), fill=DARK(col, .6), width=6)
            self.d.line((28, y + 5, S - 28, y + 5), fill=DARK(col, 1.15), width=3)
        if win:
            for k in range(4):
                self.glass(60 + k * 102, 130, 136 + k * 102, 200)

    def bricks(self, c0, mortar, bw=128, bh=42):
        self.rect(0, 0, S, S, mortar)
        for r in range(S // bh + 1):
            for c in range(-1, S // bw + 1):
                x = c * bw + (bw // 2 if r % 2 else 0)
                self.rect(x + 4, r * bh + 4, x + bw - 4, r * bh + bh - 4, DARK(c0, .8 + .35 * self.rng.random()))

    def planks(self, col, step=40):
        for k in range(0, S, step):
            self.rect(k, 0, k + step, S, DARK(col, .88 + .2 * self.rng.random()))
            self.d.line((k, 0, k, S), fill=DARK(col, .72), width=4)


def w_balc(c):                                                       # balcony door and window in one
    c.rect(0, 0, S, S, (200, 196, 188))
    c.rect(14, 14, 206, S - 8, (244, 244, 240))
    c.glass(36, 40, 184, 300)
    c.rect(36, 330, 184, 480, (228, 228, 222), (190, 190, 186), 6)
    c.rect(206, 14, S - 14, 330, (244, 244, 240))
    c.glass(226, 40, 356, 304, .34)
    c.glass(378, 40, S - 34, 304, .34)
    c.rect(206, 330, S, 350, (160, 156, 148))


def w_stair(c):
    c.rect(0, 0, S, S, (170, 172, 172))
    for yk in range(4):
        for xk in range(3):
            c.glass(14 + xk * 166, 14 + yk * 124, 166 + xk * 166, 124 + yk * 124, None, 1.15)


def _arch(c, x, y0, y1, yb, col):
    c.rect(x, (y0 + y1) / 2, S - x, yb, col)
    c.d.ellipse((x, y0, S - x, y1), fill=col)


def w_church(c):                                                     # an arched window in white plaster
    c.rect(0, 0, S, S, (236, 233, 226))
    _arch(c, 70, 24, 396, S - 20, (214, 204, 184))
    m = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(m)
    md.rectangle((112, 210, S - 112, S - 40), fill=255)
    md.ellipse((112, 66, S - 112, 354), fill=255)
    base = c.im.copy()
    c.glass(112, 66, S - 112, S - 40, None, .75)
    for x in range(112, S - 112, 48):
        c.d.line((x, 60, x, S - 40), fill=(60, 60, 58), width=5)
    for y in range(66, S - 40, 48):
        c.d.line((112, y, S - 112, y), fill=(60, 60, 58), width=5)
    base.paste(c.im, (0, 0), m)
    c.im = base
    c.d = ImageDraw.Draw(base)


def w_strip(c):
    c.rect(0, 0, S, S, (150, 154, 156))
    for k in range(4):
        c.glass(12 + k * 126, 16, 122 + k * 126, 240, None, 1.1)
        c.glass(12 + k * 126, 260, 122 + k * 126, 496, None, 1.0 if k % 2 else .8)


def w_velux(c):
    c.rect(0, 0, S, S, (88, 84, 80))
    c.glass(44, 44, S - 44, S - 44, None, 1.25)


def w_off(c):
    c.rect(0, 0, S, S, (208, 210, 210))
    for k in range(3):
        c.glass(16 + k * 164, 18, 164 + k * 164, 494, None, 1.15)


def d_block(c):
    c.rect(0, 0, S, S, (120, 126, 130))
    for k in (0, 1):
        c.glass(26 + k * 240, 24, 246 + k * 240, 490)
        c.rect(26 + k * 240, 300, 246 + k * 240, 330, (120, 126, 130))
    c.rect(236, 220, 246, 320, (230, 230, 230))


def d_church(c):
    c.rect(0, 0, S, S, (236, 233, 226))
    _arch(c, 50, 8, 380, S, (196, 186, 166))
    _arch(c, 96, 50, 340, S, (86, 54, 34))
    for x in range(104, S - 100, 38):
        c.d.line((x, 150, x, S), fill=(58, 36, 22), width=5)
    c.d.line((S // 2, 56, S // 2, S), fill=(30, 18, 10), width=8)
    for y in (220, 420):
        c.rect(96, y, S - 96, y + 14, (40, 34, 30))


def roller(col):
    def f(c):
        c.rect(0, 0, S, S, col)
        for y in range(0, S, 32):
            c.d.line((0, y, S, y), fill=DARK(col, .68), width=7)
            c.d.line((0, y + 7, S, y + 7), fill=DARK(col, 1.2), width=3)
        for k in range(3):
            c.glass(60 + k * 140, 196, 160 + k * 140, 246)
        c.rect(0, S - 22, S, S, (30, 30, 30))
    return f


def solar(c):
    c.rect(0, 0, S, S, (196, 198, 200))
    for a in range(2):
        for b in range(2):
            x0, y0 = 6 + a * 252, 6 + b * 252
            c.rect(x0, y0, x0 + 244, y0 + 244, (22, 30, 54))
            for q in range(1, 6):
                c.d.line((x0 + q * 41, y0, x0 + q * 41, y0 + 244), fill=(50, 62, 92), width=2)
                c.d.line((x0, y0 + q * 41, x0 + 244, y0 + q * 41), fill=(50, 62, 92), width=2)


def louvre(c):
    c.rect(0, 0, S, S, (70, 62, 52))
    for y in range(10, S, 40):
        c.rect(26, y, S - 26, y + 20, (112, 100, 84))
        c.rect(26, y + 20, S - 26, y + 36, (26, 24, 22))


def ac(c):
    c.rect(0, 0, S, S, (228, 228, 224))
    c.d.ellipse((60, 60, 400, 452), fill=(60, 62, 64))
    for q in range(6):
        c.d.ellipse((60 + q * 28, 60 + q * 32, 400 - q * 28, 452 - q * 32), outline=(150, 152, 152), width=5)


def meter(c):
    c.rect(0, 0, S, S, (206, 206, 200), (120, 120, 116), 18)
    c.rect(150, 110, 362, 250, (60, 66, 70))


def dish(c):
    c.rect(0, 0, S, S, (224, 224, 222))
    c.d.ellipse((90, 90, 420, 420), fill=(206, 206, 204))
    c.d.ellipse((226, 226, 286, 286), fill=(80, 80, 80))


def clock(c):
    c.rect(0, 0, S, S, (236, 233, 226))
    c.d.ellipse((20, 20, S - 20, S - 20), fill=(26, 28, 30))
    c.d.ellipse((44, 44, S - 44, S - 44), fill=(240, 238, 230))
    for q in range(12):
        a = q * math.pi / 6
        c.d.line((256 + 165 * math.cos(a), 256 + 165 * math.sin(a), 256 + 198 * math.cos(a), 256 + 198 * math.sin(a)), fill=(20, 20, 20), width=16)
    c.d.line((256, 256, 256, 100), fill=(20, 20, 20), width=14)
    c.d.line((256, 256, 356, 310), fill=(20, 20, 20), width=20)


def vent(c):
    c.rect(0, 0, S, S, (168, 172, 174))
    for y in range(40, S - 40, 44):
        c.rect(40, y, S - 40, y + 20, (70, 74, 76))


def seams(col, line, step, w):
    def f(c):
        c.rect(0, 0, S, S, col)
        for x in range(0, S, step):
            c.d.line((x, 0, x, S), fill=line, width=w)
    return f


def dock(c):
    c.rect(0, 0, S, S, (28, 28, 28))
    for x in range(-S, S, 96):
        c.d.polygon([(x, S), (x + 48, S), (x + 48 + S, 0), (x + S, 0)], fill=(230, 190, 40))


def stairs(c):
    for y in range(0, S, 64):
        c.rect(0, y, S, y + 44, (176, 172, 164))
        c.rect(0, y + 44, S, y + 64, (110, 106, 100))


def swatch(c):
    for q, n in enumerate(SWN):
        c.rect(q % 8 * 64, q // 8 * 64, q % 8 * 64 + 63, q // 8 * 64 + 63, SW[n])


DRAW = dict(
    w_roll=lambda c: c.window(shutter=.34), w_old=lambda c: c.window(frame=(112, 78, 52), transom=.34, curtain=.34),
    w_mod=lambda c: c.window(split=(.62,), curtain=.40), w_wide=lambda c: c.window(split=(.27, .73), curtain=.38, border=30),
    w_shut=lambda c: c.window(frame=(120, 84, 56), louvres=(96, 70, 48), curtain=.34), w_closed=lambda c: c.window(shutter=.97),
    w_dark=lambda c: c.window(plaster=(222, 218, 210), frame=(58, 62, 66), split=(.6,), curtain=None, border=26),
    w_bath=lambda c: c.window(cols=1, curtain=None, dark=1.5, border=44),
    w_pan=lambda c: c.window(plaster=(214, 210, 202), split=(.36, .64), border=22), w_balc=w_balc,
    w_attic=lambda c: c.window(cols=2, border=40, curtain=None, dark=.8), w_stair=w_stair, w_church=w_church, w_strip=w_strip,
    w_velux=w_velux, w_off=w_off,
    d_wood=lambda c: c.door((106, 68, 42), glassy=(150, 70, 360, 190)), d_white=lambda c: c.door((240, 240, 236), glassy=(120, 70, 392, 240)),
    d_green=lambda c: c.door((74, 92, 66), leafs=2), d_grey=lambda c: c.door((64, 68, 72), glassy=(330, 60, 400, 470), panels=((40, 60, 300, 470),)),
    d_block=d_block, d_church=d_church, d_steel=lambda c: c.door((128, 134, 138), panels=((30, 50, 482, 480),), glassy=(170, 90, 340, 210)),
    d_double=lambda c: c.door((150, 154, 156), leafs=2, panels=((30, 50, 482, 480),)),
    g_white=lambda c: c.garage((234, 234, 230)), g_brown=lambda c: c.garage((110, 72, 46), win=True), g_grey=lambda c: c.garage((104, 108, 112)),
    r_blue=roller((40, 72, 132)), r_grey=roller((156, 160, 162)), r_red=roller((150, 46, 40)), solar=solar, louvre=louvre,
    brick=lambda c: c.bricks((152, 78, 54), (184, 176, 164)), plaster=lambda c: c.rect(0, 0, S, S, (228, 222, 210)),
    conc=lambda c: c.rect(0, 0, S, S, (166, 162, 154)), ac=ac, meter=meter, dish=dish, clock=clock, vent=vent,
    wooddark=lambda c: c.planks((96, 64, 42)), woodlight=lambda c: c.planks((158, 118, 78)),
    membrane=seams((136, 134, 130), (112, 110, 106), 128, 5), copper=seams((116, 152, 134), (92, 126, 110), 85, 8),
    slate=lambda c: c.bricks((82, 84, 90), (58, 60, 64), 64, 36), dock=dock, stairs=stairs, swatch=swatch)


def make_textures(tex):
    rng = np.random.default_rng(92)
    sheet = Image.new("RGB", (PX, PX), (200, 196, 188))
    for i, name in enumerate(CELLS):
        c = Cell(rng)
        DRAW[name](c)
        im = c.im if name == "swatch" else c.noise(.12 if name in ("conc", "membrane", "copper", "plaster") else .05)
        sheet.paste(im.resize((256, 256), Image.LANCZOS), (i % NC * 256, i // NC * 256))
    sheet.save(os.path.join(tex, "det_bld_diff.png"))
    sheet.save(os.path.join(tex, "det_bldlit_diff.png"))
    k = CELLS.index("w_mod")                                          # the windows of everything else get the better picture too
    w = sheet.crop((k % NC * 256 + 4, k // NC * 256 + 4, k % NC * 256 + 252, k // NC * 256 + 252)).resize((256, 256), Image.LANCZOS)
    for n in ("det_window_diff.png", "det_window_lit_diff.png"):
        w.save(os.path.join(tex, n))
    x = np.arange(256)                                                # ribs of the sheet-metal cladding (detail_textures.cladding: one every 16 px)
    g = np.where((x / 16.0) % 1.0 < .5, 1.0, -1.0) * .55
    nm = np.dstack([np.tile(g, (256, 1)), np.zeros((256, 256)), np.ones((256, 256))])
    nm /= np.linalg.norm(nm, axis=2, keepdims=True)
    Image.fromarray(((nm * .5 + .5) * 255).astype(np.uint8)).save(os.path.join(tex, "det_clad_nrm.png"))


if __name__ == "__main__":
    make_textures(os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures"))
