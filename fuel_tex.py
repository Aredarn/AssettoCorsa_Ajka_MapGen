# -*- coding: utf-8 -*-
"""the fuel stations' one texture atlas (det_fs) and the block paving under the canopies (det_fs_paver): drawn here,
plain words in the brands' colours, no logos"""
import os

import numpy as np

W = H = 2048
BR = ["mol", "shell", "omv", "mpetrol", "agip", "oil", "agip_white", "devecser"]
# the atlas has eight brand slots: a region that needs another brand gets it in the slot of one it has not (v100)
SWAP = {"papa": {"devecser": "avia"}, "veszprem": {"devecser": "avia", "mpetrol": "orlen", "agip": "brenol"}}
BR = [SWAP.get(os.environ.get("TRACK", "").strip().lower(), {}).get(b, b) for b in BR]
WORD = dict(mol="MOL", shell="Shell", omv="OMV", mpetrol="MPetrol", agip="Agip", oil="OIL!", agip_white="Agip", devecser="MOL", avia="AVIA", orlen="ORLEN", brenol="Brenol")
# fascia ground, text, stripe, accent, pump body
LOOK = dict(mol=((0, 128, 88), (255, 255, 255), (150, 200, 30), (140, 198, 40), (225, 228, 226)),
            shell=((250, 200, 20), (214, 38, 30), (224, 84, 28), (250, 200, 20), (240, 240, 236)),
            omv=((36, 150, 62), (255, 255, 255), (20, 60, 130), (36, 150, 62), (225, 228, 230)),
            mpetrol=((246, 204, 30), (246, 204, 30), (24, 84, 60), (246, 204, 30), (240, 240, 232)),
            agip=((246, 200, 20), (20, 20, 20), (200, 30, 34), (246, 200, 20), (236, 236, 230)),
            oil=((232, 232, 228), (206, 30, 40), (206, 30, 40), (206, 30, 40), (232, 234, 236)),
            agip_white=((232, 224, 206), (20, 20, 20), (246, 200, 20), (246, 200, 20), (236, 236, 230)),
            avia=((206, 30, 40), (255, 255, 255), (238, 238, 234), (206, 30, 40), (236, 236, 232)),
            orlen=((214, 28, 36), (255, 255, 255), (238, 238, 234), (214, 28, 36), (232, 234, 236)),
            brenol=((30, 84, 160), (255, 255, 255), (246, 200, 20), (30, 84, 160), (236, 236, 232)),
            devecser=((20, 138, 76), (255, 255, 255), (206, 34, 40), (206, 34, 40), (230, 232, 230)))
SW = dict(white=(238, 238, 234), light=(212, 213, 210), grey=(150, 152, 152), dark=(72, 74, 76), black=(26, 27, 28),
          metal=(172, 176, 178), concrete=(158, 154, 146), yellow=(246, 200, 20), red=(204, 32, 34), lime=(140, 198, 40),
          green=(0, 128, 88), blue=(24, 70, 150), glass=(58, 72, 84), lamp=(255, 252, 240), beige=(214, 200, 168),
          rust=(110, 84, 64), orange=(232, 120, 30), paint=(232, 232, 226), yellowp=(226, 186, 40), hose=(18, 18, 18),
          curb=(176, 172, 164), panel=(228, 230, 232))
_SWN = list(SW)


def sw(k):
    """uv of a plain colour"""
    i = _SWN.index(k)
    return (1344 + 64 * (i % 11) + 32) / W, 1 - (1920 + 64 * (i // 11) + 32) / H


def uv(x0, y0, x1, y1, pad=2):
    """quad uv (bottom-left, bottom-right, top-right, top-left) of an atlas rectangle in pixels"""
    a, b, c, d = (x0 + pad) / W, 1 - (y1 - pad) / H, (x1 - pad) / W, 1 - (y0 + pad) / H
    return ((a, b), (c, b), (c, d), (a, d))


def make_textures(tex):
    from PIL import Image, ImageDraw, ImageFilter
    import detail_textures as DT
    rng = np.random.default_rng(91)
    im = Image.new("RGB", (W, H), (200, 200, 200))
    d = ImageDraw.Draw(im)

    def rect(x0, y0, x1, y1, c):
        d.rectangle((x0, y0, x1, y1), fill=c)

    def text(x0, y0, x1, y1, s, col, h=0.62):
        f = DT._fit_font(s, int((x1 - x0) * 0.92), int((y1 - y0) * h))
        b = d.textbbox((0, 0), s, font=f)
        d.text(((x0 + x1 - (b[2] - b[0])) / 2 - b[0], (y0 + y1 - (b[3] - b[1])) / 2 - b[1]), s, font=f, fill=col)
    prices = [("95", (30, 140, 70)), ("100", (20, 90, 170)), ("D", (30, 30, 30))]
    for i, b in enumerate(BR):
        gnd, txc, stripe, acc, body = LOOK[b]
        y = 112 * i
        for x0 in (0, 1024):
            x1 = x0 + 1023
            rect(x0, y, x1, y + 111, gnd)
            if b == "shell":
                rect(x0, y + 78, x1, y + 92, stripe)
                rect(x0, y + 93, x1, y + 111, (240, 240, 236))
            elif b == "mol" and x0 == 0:                      # dark green, then a lime leaf with the word on it
                d.polygon([(330, y + 111), (470, y), (900, y), (760, y + 111)], fill=stripe)
                d.polygon([(250, y + 111), (390, y), (420, y), (280, y + 111)], fill=(232, 236, 230))
            elif b == "devecser":
                rect(x0, y + 92, x1, y + 111, (232, 234, 230))
            elif b == "mpetrol":
                rect(x0, y + 96, x1, y + 111, (238, 238, 232))
                if x0 == 0:
                    rect(60, y + 8, 700, y + 92, stripe)
            elif b in ("agip", "oil"):
                rect(x0, y + 98, x1, y + 111, (238, 238, 232) if b == "agip" else acc)
            elif b == "agip_white":
                rect(x0, y + 84, x1, y + 111, acc)
            elif b in ("omv", "avia", "orlen", "brenol"):
                rect(x0, y + 92, x1, y + 111, stripe)
        tx = dict(mol=(480, 760), mpetrol=(80, 680)).get(b, (60, 480))
        text(tx[0], y + 6, tx[1], y + 88, WORD[b], txc, 0.8)
        # price pylon 224 x 768
        x0, y0 = 224 * i, 896
        rect(x0, y0, x0 + 223, y0 + 767, (236, 237, 236))
        rect(x0, y0, x0 + 223, y0 + 230, {"shell": (244, 244, 240), "oil": (238, 238, 236), "agip_white": (246, 200, 20)}.get(b, gnd))
        if b == "shell":
            d.ellipse((x0 + 30, y0 + 34, x0 + 194, y0 + 196), fill=(250, 200, 20))
        if b == "mpetrol":
            rect(x0, y0 + 150, x0 + 223, y0 + 230, stripe)
        text(x0 + 12, y0 + 40, x0 + 212, y0 + (150 if b == "mpetrol" else 190), WORD[b], (24, 84, 60) if b == "mpetrol" else txc, 0.7)
        for k, (nm, c) in enumerate(prices):
            yy = y0 + 250 + 104 * k
            rect(x0 + 10, yy, x0 + 213, yy + 92, (24, 25, 27))
            rect(x0 + 16, yy + 8, x0 + 78, yy + 84, c)
            text(x0 + 18, yy + 12, x0 + 76, yy + 80, nm, (255, 255, 255), 0.7)
            text(x0 + 84, yy + 10, x0 + 208, yy + 82, ("619.9", "664.9", "631.9")[k], (255, 70, 40), 0.75)
        rect(x0, y0 + 575, x0 + 223, y0 + 767, (214, 38, 30) if b == "shell" else acc)
        text(x0 + 12, y0 + 590, x0 + 212, y0 + 650, "SHOP", (255, 255, 255), 0.6)
        text(x0 + 12, y0 + 655, x0 + 212, y0 + 715, "0-24", (255, 255, 255), 0.6)
        # pump front 168 x 384
        x0, y0 = 168 * i, 1664
        rect(x0, y0, x0 + 167, y0 + 383, body)
        rect(x0, y0, x0 + 167, y0 + 60, acc)
        text(x0 + 8, y0 + 4, x0 + 160, y0 + 58, WORD[b], (255, 255, 255) if b in ("mol", "omv", "oil", "devecser", "avia", "orlen", "brenol") else (40, 40, 40), 0.6)
        rect(x0 + 22, y0 + 74, x0 + 146, y0 + 160, (40, 44, 46))
        for k in range(3):
            rect(x0 + 30, y0 + 80 + 26 * k, x0 + 138, y0 + 100 + 26 * k, (168, 184, 168))
            text(x0 + 60, y0 + 80 + 26 * k, x0 + 138, y0 + 100 + 26 * k, ("12540", "20.23", "619.9")[k], (20, 24, 20), 0.8)
        for k, (nm, c) in enumerate(prices):
            xx = x0 + 12 + 50 * k
            rect(xx, y0 + 172, xx + 44, y0 + 204, c)
            text(xx, y0 + 174, xx + 44, y0 + 202, nm, (255, 255, 255), 0.75)
            rect(xx + 6, y0 + 212, xx + 38, y0 + 300, (34, 35, 36))              # nozzle boots
            d.polygon([(xx + 12, y0 + 222), (xx + 32, y0 + 218), (xx + 28, y0 + 284), (xx + 16, y0 + 284)], fill=c)
        rect(x0, y0 + 318, x0 + 167, y0 + 383, tuple(int(v * 0.82) for v in body))
        d.rectangle((x0, y0, x0 + 167, y0 + 383), outline=(120, 122, 122), width=3)
    # shop front 384 x 256: glass, goods, posters
    x0, y0 = 1344, 1664
    rect(x0, y0, x0 + 383, y0 + 255, (52, 62, 70))
    for r in range(3):
        for k in range(24):
            c = rng.integers(60, 200, 3)
            rect(x0 + 6 + 16 * k, y0 + 66 + 56 * r, x0 + 18 + 16 * k, y0 + 108 + 56 * r, tuple(int((v + 110) // 3) for v in c))
    rect(x0, y0, x0 + 383, y0 + 40, (206, 214, 214))
    for k, c in enumerate(((220, 50, 40), (240, 200, 40), (60, 130, 60))):
        rect(x0 + 14 + 128 * k, y0 + 96, x0 + 74 + 128 * k, y0 + 186, c)
        rect(x0 + 22 + 128 * k, y0 + 108, x0 + 66 + 128 * k, y0 + 146, (245, 240, 230))
    for k in range(4):
        rect(max(x0, x0 + 128 * k - 4), y0, min(x0 + 383, x0 + 128 * k + 4), y0 + 255, (196, 198, 198))
    rect(x0, y0 + 236, x0 + 383, y0 + 255, (120, 122, 122))
    # machines 160 x 128 each: ice, gas bottles, air / water, vacuum
    for k, nm in enumerate(("JÉG", "PB GÁZ", "LEVEGŐ", "PORSZÍVÓ")):
        x0, y0 = 1728 + 160 * (k % 2), 1664 + 128 * (k // 2)
        rect(x0, y0, x0 + 159, y0 + 127, ((60, 130, 200), (200, 205, 206), (30, 90, 170), (240, 200, 30))[k])
        if k == 1:
            for q in range(5):
                d.rounded_rectangle((x0 + 6 + 31 * q, y0 + 40, x0 + 32 + 31 * q, y0 + 122), 10,
                                    fill=(186, 60, 40) if q % 2 else (190, 190, 186))
            for q in range(0, 160, 12):
                d.line((x0 + q, y0 + 34, x0 + q, y0 + 127), fill=(110, 112, 112), width=2)
            text(x0 + 4, y0 + 2, x0 + 156, y0 + 32, nm, (200, 30, 30), 0.8)
        else:
            text(x0 + 6, y0 + 10, x0 + 154, y0 + 60, nm, (255, 255, 255) if k != 3 else (30, 30, 30), 0.7)
            rect(x0 + 40, y0 + 74, x0 + 120, y0 + 120, (235, 238, 240) if k == 0 else (50, 52, 54))
    # door 224 x 448: glass double door; signs below
    x0, y0 = 1792, 896
    rect(x0, y0, x0 + 223, y0 + 447, (188, 190, 190))
    for k in (0, 1):
        rect(x0 + 12 + 104 * k, y0 + 14, x0 + 106 + 104 * k, y0 + 430, (60, 74, 84))
        rect(x0 + (98 if k == 0 else 120), y0 + 190, x0 + (104 if k == 0 else 126), y0 + 290, (220, 220, 220))
    rect(x0 + 50, y0 + 130, x0 + 90, y0 + 180, (236, 236, 230))
    rect(x0, y0 + 680, x0 + 223, y0 + 767, (240, 240, 236))
    text(x0 + 4, y0 + 682, x0 + 220, y0 + 766, "AUTÓMOSÓ", (20, 70, 150), 0.7)
    for k, c in SW.items():
        i = _SWN.index(k)
        x, y = 1344 + 64 * (i % 11), 1920 + 64 * (i // 11)
        rect(x, y, x + 63, y + 63, c)
    im = im.filter(ImageFilter.GaussianBlur(0.4))
    A = np.asarray(im, np.float32) * (0.975 + 0.05 * rng.random((H, W, 1)))
    Image.fromarray(np.clip(A, 0, 255).astype(np.uint8)).save(os.path.join(tex, "det_fs_diff.png"))
    # light concrete block paving
    P = 512
    A = np.full((P, P, 3), (172, 168, 160), np.float32)
    for r in range(16):
        for c in range(8):
            y, x = r * 32, (c * 64 + (32 if r % 2 else 0)) % P
            t = 0.93 + 0.12 * rng.random()
            A[y:y + 31, x:x + 63] *= t
            if x + 63 > P:
                A[y:y + 31, :x + 63 - P] *= t
            A[y:y + 32, (x + 63) % P] *= 0.82
    A[31::32] *= 0.82
    n = np.asarray(Image.fromarray((rng.random((32, 32)) * 255).astype(np.uint8)).resize((P, P), Image.BICUBIC), np.float32) / 255
    A *= (0.86 + 0.2 * n)[..., None] * (0.96 + 0.08 * rng.random((P, P, 1)))
    Image.fromarray(np.clip(A, 0, 255).astype(np.uint8)).save(os.path.join(tex, "det_fs_paver_diff.png"))
