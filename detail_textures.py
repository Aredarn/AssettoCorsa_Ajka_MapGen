"""
detail_textures.py - textures for the village and roadside detail.

  scans (Poly Haven, CC0)  -> textures/det_<key>_diff.png / _nrm.png at 1024 px, graded for Bakony villages
  painted (Pillow)         -> windows, doors, delineator posts, village name / end-of-village signs,
                              bus-stop sign, priority-road sign, wire
Each material comes with its real-world tile size (metres per texture repeat) in SIZES.
"""
import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
PH = os.path.join(HERE, "assets", "polyhaven")
TEX = os.path.join(HERE, "textures")


def busstation_text():
    """the town on the bus station: Ajka's said "Zirc" in every map up to v102"""
    import trackcfg as TC
    return {"ajka": "Ajka", "ajka_ext": "Ajka", "papa": "Pápa", "veszprem": "Veszprém"}.get(TC.NAME, "Zirc") + ", autóbusz-állomás"

FONT_BOLD = r"C:/Windows/Fonts/arialbd.ttf"
FONT = r"C:/Windows/Fonts/arial.ttf"

# key: (poly haven asset, metres per repeat, saturation, gain, tint)
SCANS = {
    "wall_white": ("white_rough_plaster", 1.0, 0.6, 1.02, (1.0, 1.0, 0.98)),
    "wall_beige": ("beige_wall_001", 3.0, 0.68, 1.0, (1.0, 0.98, 0.94)),
    "wall_yellow": ("yellow_plaster", 2.0, 0.45, 1.06, (1.04, 0.98, 0.86)),
    "roof_clay": ("clay_roof_tiles_02", 2.5, 0.80, 0.92, (1.0, 0.97, 0.95)),   # orange-red clay, a bit weathered (Street View 2024)
    "roof_clay2": ("clay_roof_tiles_03", 2.6, 0.72, 0.86, (1.0, 0.97, 0.95)),
    "roof_grey": ("grey_roof_tiles", 3.0, 0.8, 1.0, (1.0, 1.0, 1.0)),
    "roof_iron": ("corrugated_iron", 1.12, 0.6, 1.0, (1.0, 1.0, 1.0)),
    "wood": ("brown_planks_03", 1.0, 0.9, 1.0, (1.0, 1.0, 1.0)),
    "concrete": ("concrete_wall_008", 2.71, 0.5, 0.82, (1.0, 0.99, 0.97)),   # fence base: weathered
    "socle": ("concrete_wall_008", 2.71, 0.45, 0.80, (1.04, 0.97, 0.88)),   # the darker beige-brown house plinth
    "stone": ("quarry_wall", 3.0, 0.55, 0.92, (1.04, 1.0, 0.92)),            # Csesznek castle: pale limestone masonry
}
CONTRAST = {"wall_white": 0.16, "wall_beige": 0.6, "wall_yellow": 0.5}
SIZES = {k: v[1] for k, v in SCANS.items()}
SIZES["metal"] = 1.0


def _scan(key, px=1024):
    aid, size_m, sat, gain, tint = SCANS[key]
    d = Image.open(os.path.join(PH, aid, "%s_Diffuse_2k.png" % aid)).convert("RGB").resize((px, px), Image.LANCZOS)
    a = np.asarray(d, dtype=np.float32) / 255.0
    g = a.mean(-1, keepdims=True)
    a = (g + (a - g) * sat) * gain * np.array(tint, np.float32)
    c = CONTRAST.get(key, 1.0)
    if c != 1.0:                                   # calm blotchy scans down to house scale
        m = a.reshape(-1, 3).mean(0)
        a = m + (a - m) * c
    Image.fromarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)).save(os.path.join(TEX, "det_%s_diff.png" % key))
    n = Image.open(os.path.join(PH, aid, "%s_nor_gl_2k.png" % aid)).convert("RGB").resize((px, px), Image.LANCZOS)
    n.save(os.path.join(TEX, "det_%s_nrm.png" % key))


def _window(path):
    W, H = 256, 256
    im = Image.new("RGB", (W, H), (236, 234, 228))
    d = ImageDraw.Draw(im)
    # glass with sky reflection gradient
    g = np.zeros((H, W, 3), np.float32)
    yy = np.linspace(0, 1, H)[:, None]
    xx = np.linspace(0, 1, W)[None, :]
    g[...] = (np.array([60, 72, 84]) * (1 - yy[..., None]) + np.array([26, 30, 34]) * yy[..., None])
    g += (25 * np.exp(-((xx - yy * 0.6 - 0.15) / 0.08) ** 2))[..., None]          # reflection streak
    glass = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
    im.paste(glass.crop((22, 22, W - 22, H - 22)), (22, 22))
    d.rectangle((0, 0, W - 1, H - 1), outline=(250, 250, 246), width=22)            # frame
    d.rectangle((W // 2 - 7, 22, W // 2 + 7, H - 22), fill=(240, 240, 236))         # mullion
    d.rectangle((22, int(H * 0.36) - 6, W - 22, int(H * 0.36) + 6), fill=(240, 240, 236))
    d.rectangle((0, H - 18, W, H), fill=(205, 200, 190))                           # sill
    # roller shutter, part lowered (nearly every village house on 8301 has one)
    sh = int(H * 0.30)
    d.rectangle((22, 22, W - 22, 22 + sh), fill=(214, 206, 188))
    for yy_ in range(22, 22 + sh, 7):
        d.line((22, yy_, W - 22, yy_), fill=(176, 168, 150), width=2)
    im.save(path)


def _door(path):
    W, H = 128, 256
    a = np.zeros((H, W, 3), np.float32)
    rng = np.random.default_rng(3)
    base = np.array([96, 62, 38], np.float32)
    grain = np.cumsum(rng.normal(0, 1, (H, W)), axis=0)
    grain = (grain - grain.mean()) / (grain.std() + 1e-6)
    a[...] = base * (1 + 0.08 * grain[..., None])
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for y0, y1 in ((20, 110), (130, 236)):
        d.rectangle((16, y0, W - 16, y1), outline=(62, 40, 24), width=5)
    d.ellipse((W - 30, 120, W - 18, 132), fill=(180, 160, 110))
    im.save(path)


def _delineator(path):
    """Hungarian delineator post: white, black band near the top with a reflector"""
    W, H = 64, 256
    im = Image.new("RGB", (W, H), (238, 238, 232))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 22, W, 70), fill=(18, 18, 18))
    d.rectangle((14, 30, W - 14, 62), fill=(245, 245, 240))                         # white reflector
    d.rectangle((0, H - 24, W, H), fill=(170, 165, 150))                           # dirty foot
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    im.save(path)


def _fit_font(text, max_w, max_h, bold=True):
    size = max_h
    while size > 8:
        f = ImageFont.truetype(FONT_BOLD if bold else FONT, size)
        b = f.getbbox(text)
        if b[2] - b[0] <= max_w and b[3] - b[1] <= max_h:
            return f
        size -= 2
    return ImageFont.truetype(FONT_BOLD if bold else FONT, 8)


def village_sign(name, end=False, path=None):
    """white board, black border and name; end-of-village sign has a red diagonal bar"""
    W, H = 1024, 384
    im = Image.new("RGB", (W, H), (246, 246, 242))
    d = ImageDraw.Draw(im)
    d.rectangle((10, 10, W - 11, H - 11), outline=(20, 20, 20), width=14)
    f = _fit_font(name, W - 120, int(H * 0.42))
    b = d.textbbox((0, 0), name, font=f)
    d.text(((W - (b[2] - b[0])) / 2 - b[0], (H - (b[3] - b[1])) / 2 - b[1]), name, font=f, fill=(15, 15, 15))
    if end:
        d.line((40, H - 40, W - 40, 40), fill=(200, 20, 30), width=34)
    im.save(path)
    return path


def _bus_stop(path):
    W = H = 256
    im = Image.new("RGB", (W, H), (0, 82, 160))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, W - 7, H - 7), outline=(245, 245, 245), width=8)
    # bus pictogram
    d.rounded_rectangle((52, 60, 204, 176), radius=16, fill=(245, 245, 245))
    d.rectangle((66, 74, 190, 120), fill=(0, 82, 160))
    for x0 in (66, 108, 150):
        d.rectangle((x0 + 4, 78, x0 + 36, 116), fill=(245, 245, 245))
    d.ellipse((70, 160, 104, 194), fill=(245, 245, 245))
    d.ellipse((152, 160, 186, 194), fill=(245, 245, 245))
    d.ellipse((78, 168, 96, 186), fill=(0, 82, 160))
    d.ellipse((160, 168, 178, 186), fill=(0, 82, 160))
    im.save(path)


def _priority_road(path):
    W = H = 256
    im = Image.new("RGB", (W, H), (150, 150, 150))
    d = ImageDraw.Draw(im)
    c = W / 2
    d.polygon([(c, 4), (W - 4, c), (c, H - 4), (4, c)], fill=(248, 248, 248))
    d.polygon([(c, 34), (W - 34, c), (c, H - 34), (34, c)], fill=(250, 196, 0))
    d.polygon([(c, 4), (W - 4, c), (c, H - 4), (4, c)], outline=(30, 30, 30))
    im.save(path)


def _galvanized(path):
    """smooth galvanized steel for guardrails and poles: light grey with faint horizontal streaks"""
    W, H = 512, 128
    rng = np.random.default_rng(4)
    streak = np.cumsum(rng.normal(0, 1, (H, W)), axis=1)
    streak = (streak - streak.mean(axis=1, keepdims=True)) / (streak.std() + 1e-6)
    spots = Image.fromarray((rng.random((H // 8, W // 8)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    a = 118 + 6 * streak + 0.06 * (np.asarray(spots, np.float32) - 128)    # weathered galvanised grey (was 168: white in game)
    rgb = np.dstack([a * 0.99, a * 1.0, a * 1.02])
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(path)


def _plain(path, rgb, size=8):
    Image.new("RGB", (size, size), rgb).save(path)


def _sign_back(path):
    W = H = 64
    a = np.full((H, W, 3), 168, np.float32)
    a += np.random.default_rng(1).normal(0, 6, (H, W, 1))
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(path)


def _asphalt_plain():
    """plain asphalt for side roads: the strip of the road texture between edge line and centre dashes"""
    for kind in ("diff", "nrm"):
        im = Image.open(os.path.join(TEX, "road_%s.png" % kind))
        W, H = im.size
        im.crop((int(0.08 * W), 0, int(0.44 * W), H)).resize((512, 2048), Image.LANCZOS).save(
            os.path.join(TEX, "det_asphalt_%s.png" % kind))


# Mapillary sign values -> painted sign key
MLY_SIGNS = {
    "regulatory--yield": "yield",
    "regulatory--stop": "stop",
    "warning--crossroads": "w_crossroads",
    "warning--junction-with-a-side-road-perpendicular-left": "w_side_left",
    "warning--junction-with-a-side-road-perpendicular-right": "w_side_right",
    "regulatory--one-way-straight": "oneway",
    "regulatory--road-closed-to-vehicles": "closed",
    "regulatory--no-entry": "noentry",
}


def mly_sign_key(value):
    if not value:
        return None
    for prefix, key in MLY_SIGNS.items():
        if value.startswith(prefix):
            return key
    return None


def _sign_faces():
    S = 256
    RED, WHITE, BLACK, BLUE = (200, 22, 32), (246, 246, 242), (20, 20, 20), (0, 82, 160)
    grey = (150, 150, 150)
    def save(im, key):
        im.save(os.path.join(TEX, "det_sg_%s_diff.png" % key))
    im = Image.new("RGB", (S, S), grey); d = ImageDraw.Draw(im)                      # yield
    d.polygon([(8, 20), (S - 8, 20), (S / 2, S - 12)], fill=RED)
    d.polygon([(46, 42), (S - 46, 42), (S / 2, S - 58)], fill=WHITE)
    save(im, "yield")
    im = Image.new("RGB", (S, S), grey); d = ImageDraw.Draw(im)                      # stop
    pts = [(S / 2 + 120 * math.cos(math.radians(22.5 + 45 * k)), S / 2 + 120 * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)]
    d.polygon(pts, fill=WHITE)
    pts = [(S / 2 + 110 * math.cos(math.radians(22.5 + 45 * k)), S / 2 + 110 * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)]
    d.polygon(pts, fill=RED)
    f = _fit_font("STOP", 190, 80)
    b = d.textbbox((0, 0), "STOP", font=f)
    d.text(((S - (b[2] - b[0])) / 2 - b[0], (S - (b[3] - b[1])) / 2 - b[1]), "STOP", font=f, fill=WHITE)
    save(im, "stop")
    for key, sym in (("w_crossroads", "x"), ("w_side_left", "l"), ("w_side_right", "r")):  # warning triangles
        im = Image.new("RGB", (S, S), grey); d = ImageDraw.Draw(im)
        d.polygon([(S / 2, 12), (S - 8, S - 22), (8, S - 22)], fill=RED)
        d.polygon([(S / 2, 52), (S - 46, S - 44), (46, S - 44)], fill=WHITE)
        cx, cy = S / 2, S * 0.6
        d.line((cx, cy - 46, cx, cy + 46), fill=BLACK, width=14)
        if sym == "x":
            d.line((cx - 46, cy, cx + 46, cy), fill=BLACK, width=14)
        elif sym == "l":
            d.line((cx - 46, cy, cx, cy), fill=BLACK, width=14)
        else:
            d.line((cx, cy, cx + 46, cy), fill=BLACK, width=14)
        save(im, key)
    im = Image.new("RGB", (S, S), BLUE); d = ImageDraw.Draw(im)                      # one way
    d.rectangle((6, 6, S - 7, S - 7), outline=WHITE, width=8)
    d.rectangle((S / 2 - 18, 90, S / 2 + 18, 220), fill=WHITE)
    d.polygon([(S / 2, 34), (S / 2 + 56, 100), (S / 2 - 56, 100)], fill=WHITE)
    save(im, "oneway")
    im = Image.new("RGB", (S, S), grey); d = ImageDraw.Draw(im)                      # road closed
    d.ellipse((8, 8, S - 8, S - 8), fill=RED)
    d.ellipse((40, 40, S - 40, S - 40), fill=WHITE)
    save(im, "closed")
    im = Image.new("RGB", (S, S), grey); d = ImageDraw.Draw(im)                      # no entry
    d.ellipse((8, 8, S - 8, S - 8), fill=RED)
    d.rectangle((40, S / 2 - 22, S - 40, S / 2 + 22), fill=WHITE)
    save(im, "noentry")


def make_all(village_names=()):
    os.makedirs(TEX, exist_ok=True)
    for k in SCANS:
        _scan(k)
    _window(os.path.join(TEX, "det_window_diff.png"))
    _door(os.path.join(TEX, "det_door_diff.png"))
    _delineator(os.path.join(TEX, "det_delineator_diff.png"))
    _bus_stop(os.path.join(TEX, "det_busstop_diff.png"))
    _priority_road(os.path.join(TEX, "det_priority_diff.png"))
    _plain(os.path.join(TEX, "det_wire_diff.png"), (30, 30, 32))
    _galvanized(os.path.join(TEX, "det_metal_diff.png"))
    for stale in ("det_metal_nrm.png",):
        if os.path.exists(os.path.join(TEX, stale)):
            os.remove(os.path.join(TEX, stale))
    _sign_back(os.path.join(TEX, "det_signback_diff.png"))
    import landmarks as LM
    make_landmark_textures(LM.SHOPS)
    make_railway_textures()
    make_curve_sign_textures()
    _sign_faces_more()
    _sign_faces_town()
    make_house_palette()
    _asphalt_plain()
    if not os.path.exists(os.path.join(TEX, "det_street_diff.png")):
        import photo_tex                                  # the one-piece street network's seamless asphalt
        photo_tex.make_street(TEX)
    import junctions
    junctions.make_textures(TEX)
    import water
    water.make_textures(TEX)
    import wear
    wear.make_textures(TEX)
    import places
    places.make_textures(TEX)                             # the yellow block, garage doors, house numbers
    import carmodels
    carmodels.make_textures(TEX)                          # the driver's cars: fronts, rears, rims
    import fences
    fences.make_textures(TEX)
    import fuel_tex
    fuel_tex.make_textures(TEX)                           # the fuel stations' atlas
    import bld_tex
    bld_tex.make_textures(TEX)                            # the buildings' atlas (v92)
    import roadside98
    roadside98.make_textures(TEX)                         # crosses, stands, bales, log piles (v98)
    import ajka_landmarks
    ajka_landmarks.make_textures(TEX)                     # Ajka's landmarks: storey tiles, silver vault, helipad                             # fence panels with alpha
    _sign_faces()
    import city
    city.make_textures(TEX)
    out = {}
    for nm in village_names:
        slug = slugify(nm)
        out[nm] = (village_sign(nm, False, os.path.join(TEX, "det_sign_%s_diff.png" % slug)),
                   village_sign(nm, True, os.path.join(TEX, "det_signend_%s_diff.png" % slug)))
    return out


def slugify(name):
    tr = str.maketrans("\u00e1\u00e9\u00ed\u00f3\u00f6\u0151\u00fa\u00fc\u0171\u00c1\u00c9\u00cd\u00d3\u00d6\u0150\u00da\u00dc\u0170",
                       "aeiooouuuAEIOOOUUU")
    return "".join(c if c.isalnum() else "_" for c in name.translate(tr)).lower()


if __name__ == "__main__":
    make_all(["Bakonykopp\u00e1ny", "Bakonyb\u00e9l", "B\u00e9b"])
    print("detail textures written to", TEX)


# ------------------------------------------------------------------ landmarks (landmarks.py)
def _text_band(path, text, bg, fg, W=1024, H=192, border=None, underline=None):
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    if border:
        d.rectangle((6, 6, W - 7, H - 7), outline=border, width=10)
    f = _fit_font(text, W - 80, int(H * 0.62))
    b = d.textbbox((0, 0), text, font=f)
    d.text(((W - (b[2] - b[0])) / 2 - b[0], (H - (b[3] - b[1])) / 2 - b[1]), text, font=f, fill=fg)
    if underline:
        y = int(H * 0.86)
        for k, c in enumerate(underline):
            d.rectangle((W * 0.18, y + k * 9, W * 0.82, y + k * 9 + 5), fill=c)
    im.save(path)


def make_landmark_textures(shop_names=()):
    rng = np.random.default_rng(12)
    # road paint for zebra crossings: white with wear
    W = H = 256
    a = np.full((H, W, 3), 232.0)
    wear = np.asarray(Image.fromarray((rng.random((32, 32)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC),
                      np.float32) / 255.0
    a *= (0.82 + 0.18 * wear)[..., None]
    a[rng.random((H, W)) < 0.04] *= 0.55                                   # asphalt grain showing through
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(os.path.join(TEX, "det_paint_diff.png"))
    # pedestrian crossing sign (Hungarian blue square, white triangle, walking figure)
    S = 256
    im = Image.new("RGB", (S, S), (167, 167, 167))
    d = ImageDraw.Draw(im)
    d.rectangle((8, 8, S - 9, S - 9), fill=(0, 82, 160), outline=(245, 245, 245), width=6)
    d.polygon([(S / 2, 34), (S - 34, S - 44), (34, S - 44)], fill=(245, 245, 245))
    cx = S / 2
    d.ellipse((cx - 9, 92, cx + 9, 110), fill=(15, 15, 15))
    d.line((cx, 112, cx - 4, 158), fill=(15, 15, 15), width=10)
    d.line((cx - 4, 158, cx - 22, 190), fill=(15, 15, 15), width=9)
    d.line((cx - 4, 158, cx + 18, 188), fill=(15, 15, 15), width=9)
    d.line((cx - 2, 124, cx - 22, 146), fill=(15, 15, 15), width=7)
    d.line((cx - 2, 124, cx + 20, 142), fill=(15, 15, 15), width=7)
    for k in range(5):                                                     # zebra under the figure
        d.rectangle((60 + k * 28, 196, 74 + k * 28, 204), fill=(15, 15, 15))
    im.save(os.path.join(TEX, "det_sign_crossing_diff.png"))
    # ribbed metal cladding: Tesco red, blue band
    def cladding(path, rgb):
        Wc, Hc = 256, 256
        x = np.arange(Wc)
        rib = 0.86 + 0.14 * (np.abs(((x / 16.0) % 1.0) - 0.5) * 2)
        b = np.array(rgb, np.float32)[None, None, :] * rib[None, :, None] * np.ones((Hc, 1, 1))
        b *= (0.95 + 0.05 * rng.random((Hc, Wc)))[..., None]
        Image.fromarray(np.clip(b, 0, 255).astype(np.uint8)).save(path)
    cladding(os.path.join(TEX, "det_clad_red_diff.png"), (196, 32, 38))
    cladding(os.path.join(TEX, "det_clad_blue_diff.png"), (18, 62, 150))
    cladding(os.path.join(TEX, "det_clad_grey_diff.png"), (196, 198, 196))
    _text_band(os.path.join(TEX, "det_shop_tesco_diff.png"), "TESCO", (18, 62, 150), (250, 250, 250),
               underline=[(220, 30, 40)] * 3)
    for name, bg, fg in shop_names:
        _text_band(os.path.join(TEX, "det_shop_%s_diff.png" % slugify(name)), name, bg, fg)
    # shop window / entrance glass
    Wg, Hg = 256, 256
    g = np.zeros((Hg, Wg, 3), np.float32)
    yy = np.linspace(0, 1, Hg)[:, None]
    g[...] = np.array([70, 88, 102]) * (1 - yy[..., None]) + np.array([28, 34, 40]) * yy[..., None]
    g[:, ::64] = (150, 152, 150)
    g[::128, :] = (150, 152, 150)
    Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).save(os.path.join(TEX, "det_glass_diff.png"))
    # bufe sign, bus station sign, fuel canopy band
    _text_band(os.path.join(TEX, "det_sign_bufe_diff.png"), "SZERPENTIN BÜFÉ", (120, 72, 36), (250, 236, 200),
               border=(70, 40, 18))
    _text_band(os.path.join(TEX, "det_sign_busstation_diff.png"), busstation_text(), (0, 82, 160),
               (250, 250, 250), border=(245, 245, 245))
    _text_band(os.path.join(TEX, "det_fuel_band_diff.png"), "", (236, 236, 236), (0, 0, 0),
               underline=[(30, 120, 60), (30, 120, 60)])
    _plain(os.path.join(TEX, "det_red_brick_diff.png"), (92, 50, 38))


def make_railway_textures():
    rng = np.random.default_rng(31)
    # ballast with concrete sleepers: 2.9 m wide (u 0..1 on the top, the shoulders run to -0.3 / 1.3), 6 m along
    # (v 0..1) = 10 sleepers at 0.6 m
    W, H = 512, 1024
    g = rng.normal(0, 1, (H // 2, W // 2))
    g = np.asarray(Image.fromarray(((g - g.min()) / (g.max() - g.min()) * 255).astype(np.uint8)).resize((W, H)), np.float32) / 255.0
    a = np.dstack([96 + 50 * g, 92 + 48 * g, 86 + 44 * g])
    a *= (0.8 + 0.4 * rng.random((H, W)))[..., None]
    u = (np.arange(W) + 0.5) / W
    v = (np.arange(H) + 0.5) / H
    sl = (np.abs(((v * 10.0) % 1.0) - 0.5) < 0.13)[:, None] & (np.abs(u - 0.5) < 0.45)[None, :]
    a[sl] = np.array([150, 148, 140]) * (0.9 + 0.1 * rng.random((int(sl.sum()), 1)))
    rust = (np.abs(np.abs(u - 0.5) - 0.256) < 0.03)[None, :] & np.ones((H, 1), bool)
    a[rust] = a[rust] * 0.55 + np.array([110, 70, 45]) * 0.45
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(os.path.join(TEX, "det_ballast_diff.png"))
    _plain(os.path.join(TEX, "det_rail_diff.png"), (92, 84, 78))
    _plain(os.path.join(TEX, "det_rail_rust_diff.png"), (104, 66, 44))
    # disused line: the same bed, overgrown (grass and weeds through the ballast)
    weeds = np.asarray(Image.fromarray((rng.random((H // 16, W // 16)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255.0
    wm = np.clip((weeds - 0.35) * 2.2, 0, 1)[..., None]
    old = a * 0.9 * (1 - wm) + np.dstack([60 + 30 * g, 82 + 34 * g, 40 + 14 * g]) * wm
    Image.fromarray(np.clip(old, 0, 255).astype(np.uint8)).save(os.path.join(TEX, "det_ballast_old_diff.png"))
    S = 256                                                   # red-white striped board (crossbucks, barrier booms)
    im = Image.new("RGB", (S, 64), (245, 245, 245))
    d = ImageDraw.Draw(im)
    for k in range(0, S, 64):
        d.rectangle((k, 0, k + 31, 63), fill=(210, 20, 30))
    d.rectangle((0, 0, S - 1, 63), outline=(210, 20, 30), width=4)
    im.save(os.path.join(TEX, "det_rail_x_diff.png"))
    _plain(os.path.join(TEX, "det_red_light_diff.png"), (200, 24, 24))
    _plain(os.path.join(TEX, "det_white_light_diff.png"), (235, 235, 225))
    im = Image.new("RGB", (S, S), (167, 167, 167))         # warning: level crossing with barrier
    d = ImageDraw.Draw(im)
    d.polygon([(S / 2, 12), (S - 8, S - 22), (8, S - 22)], fill=(200, 20, 30))
    d.polygon([(S / 2, 52), (S - 46, S - 44), (46, S - 44)], fill=(245, 245, 245))
    for k in range(4):
        x0 = 78 + k * 26
        d.rectangle((x0, 140, x0 + 8, 196), fill=(15, 15, 15))
    d.rectangle((70, 150, 186, 160), fill=(15, 15, 15))
    d.rectangle((70, 172, 186, 182), fill=(15, 15, 15))
    im.save(os.path.join(TEX, "det_sign_rail_diff.png"))
    import railway as _RWt
    _RWt.make_textures(TEX)                              # crossings: Andrew cross, panels, lamps, countdown boards


def make_curve_sign_textures():
    S = 256
    for side in ("l", "r"):
        # chevron board (irányjelző tábla): red board, white chevrons pointing into the bend
        W, H = 192, 256
        im = Image.new("RGB", (W, H), (205, 22, 30))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, W - 1, H - 1), outline=(245, 245, 245), width=6)
        for k in (-1, 1):
            cy = H / 2 + k * 52
            pts = [(W * 0.70, cy - 46), (W * 0.30, cy), (W * 0.70, cy + 46), (W * 0.84, cy + 46), (W * 0.44, cy), (W * 0.84, cy - 46)]
            if side == "r":
                pts = [(W - x, y) for x, y in pts]
            d.polygon(pts, fill=(250, 250, 250))
        im.save(os.path.join(TEX, "det_chevron_%s_diff.png" % side))
        # curve warning triangle
        im = Image.new("RGB", (S, S), (167, 167, 167))
        d = ImageDraw.Draw(im)
        d.polygon([(S / 2, 12), (S - 8, S - 22), (8, S - 22)], fill=(200, 20, 30))
        d.polygon([(S / 2, 52), (S - 46, S - 44), (46, S - 44)], fill=(245, 245, 245))
        cx = S / 2
        pts = [(cx + 6, 196), (cx + 6, 140), (cx - 22, 104)]
        if side == "r":
            pts = [(2 * cx - x, y) for x, y in pts]
        d.line(pts, fill=(15, 15, 15), width=13, joint="curve")
        tip = pts[-1]
        dx = -1 if side == "l" else 1
        d.polygon([(tip[0] + dx * 14, tip[1] - 14), (tip[0] - dx * 8, tip[1] - 6), (tip[0] + dx * 4, tip[1] + 16)], fill=(15, 15, 15))
        im.save(os.path.join(TEX, "det_warn_curve_%s_diff.png" % side))
    # speed limit 60
    im = Image.new("RGB", (S, S), (167, 167, 167))
    d = ImageDraw.Draw(im)
    d.ellipse((6, 6, S - 7, S - 7), fill=(205, 22, 30))
    d.ellipse((34, 34, S - 35, S - 35), fill=(250, 250, 250))
    f = _fit_font("60", 130, 120)
    b = d.textbbox((0, 0), "60", font=f)
    d.text(((S - (b[2] - b[0])) / 2 - b[0], (S - (b[3] - b[1])) / 2 - b[1]), "60", font=f, fill=(15, 15, 15))
    im.save(os.path.join(TEX, "det_limit60_diff.png"))


# ------------------------------------------------------------------ more Mapillary sign types (whole loop)
MLY_SIGNS.update({
    "regulatory--priority-road": "priority", "regulatory--end-of-priority-road": "priority_end",
    "regulatory--no-overtaking": "noovertake", "regulatory--no-stopping": "nostop", "regulatory--no-parking": "nopark",
    "warning--wild-animals": "w_deer", "warning--road-bump": "w_bump", "warning--slippery-road-surface": "w_slip",
    "warning--railroad-crossing-with-barriers": "w_rail", "warning--railroad-crossing-without-barriers": "w_train",
    "warning--curve-left": "w_curve_l", "warning--curve-right": "w_curve_r",
    "warning--double-curve-first-left": "w_dcurve_l", "warning--double-curve-first-right": "w_dcurve_r",
    "warning--other-danger": "w_danger", "warning--pedestrians-crossing": "w_ped", "warning--children": "w_children",
    "warning--uneven-road": "w_uneven", "complementary--chevron-left": "chev_l", "complementary--chevron-right": "chev_r",
    "information--pedestrians-crossing": "i_ped", "information--parking": "i_park",
    "information--general-directions": "i_dir",
})
LIMITS = (20, 30, 40, 50, 60, 70, 80, 90)
_base_key = mly_sign_key


def mly_sign_key(value):                                    # noqa: F811  (extends the first version)
    if value and value.startswith("regulatory--maximum-speed-limit-"):
        try:
            n = int(value.split("limit-")[1].split("--")[0])
        except ValueError:
            return None
        return "limit%d" % n if n in LIMITS else None
    return _base_key(value)


def mly_sign_size(key):
    """board width, height, height of the bottom edge (m)"""
    if key.startswith("chev"):
        return 0.5, 0.65, 0.95
    if key == "i_dir":
        return 1.5, 0.5, 1.9
    if key == "i_interchange":
        return 2.2, 1.3, 1.6
    if key.startswith("w_"):
        return 0.9, 0.8, 1.7
    return 0.7, 0.7, 1.8


def _sign_faces_more():
    S = 256
    RED, WHITE, BLACK, BLUE, GREY = (200, 22, 32), (246, 246, 242), (20, 20, 20), (0, 82, 160), (150, 150, 150)

    def save(im, key):
        im.save(os.path.join(TEX, "det_sg_%s_diff.png" % key))

    def tri():
        im = Image.new("RGB", (S, S), GREY)
        d = ImageDraw.Draw(im)
        d.polygon([(S / 2, 12), (S - 8, S - 22), (8, S - 22)], fill=RED)
        d.polygon([(S / 2, 52), (S - 46, S - 44), (46, S - 44)], fill=WHITE)
        return im, d

    def ring():
        im = Image.new("RGB", (S, S), GREY)
        d = ImageDraw.Draw(im)
        d.ellipse((6, 6, S - 7, S - 7), fill=RED)
        d.ellipse((34, 34, S - 35, S - 35), fill=WHITE)
        return im, d

    def person(d, cx, top, sc=1.0):
        d.ellipse((cx - 8 * sc, top, cx + 8 * sc, top + 16 * sc), fill=BLACK)
        d.line((cx, top + 18 * sc, cx - 3 * sc, top + 58 * sc), fill=BLACK, width=int(9 * sc))
        d.line((cx - 3 * sc, top + 58 * sc, cx - 18 * sc, top + 88 * sc), fill=BLACK, width=int(8 * sc))
        d.line((cx - 3 * sc, top + 58 * sc, cx + 16 * sc, top + 86 * sc), fill=BLACK, width=int(8 * sc))
        d.line((cx - 2 * sc, top + 28 * sc, cx - 18 * sc, top + 48 * sc), fill=BLACK, width=int(6 * sc))
        d.line((cx - 2 * sc, top + 28 * sc, cx + 18 * sc, top + 44 * sc), fill=BLACK, width=int(6 * sc))
    for n in LIMITS:
        im, d = ring()
        f = _fit_font(str(n), 130, 120)
        b = d.textbbox((0, 0), str(n), font=f)
        d.text(((S - (b[2] - b[0])) / 2 - b[0], (S - (b[3] - b[1])) / 2 - b[1]), str(n), font=f, fill=BLACK)
        save(im, "limit%d" % n)
    for key, stripes in (("priority", False), ("priority_end", True)):
        im = Image.new("RGB", (S, S), GREY)
        d = ImageDraw.Draw(im)
        c = S / 2
        d.polygon([(c, 6), (S - 6, c), (c, S - 6), (6, c)], fill=WHITE)
        d.polygon([(c, 22), (S - 22, c), (c, S - 22), (22, c)], fill=BLACK)
        d.polygon([(c, 30), (S - 30, c), (c, S - 30), (30, c)], fill=WHITE)
        d.polygon([(c, 62), (S - 62, c), (c, S - 62), (62, c)], fill=(245, 196, 20))
        if stripes:
            for o in (-14, 0, 14):
                d.line((60 + o, S - 60 + o, S - 60 + o, 60 + o), fill=BLACK, width=7)
        save(im, key)
    im, d = ring()                                              # no overtaking: red car left, black car right
    for x0, col in ((62, RED), (140, BLACK)):
        d.rounded_rectangle((x0, 112, x0 + 54, 150), radius=8, fill=col)
        d.rounded_rectangle((x0 + 10, 96, x0 + 44, 118), radius=6, fill=col)
        d.ellipse((x0 + 6, 144, x0 + 20, 158), fill=col)
        d.ellipse((x0 + 34, 144, x0 + 48, 158), fill=col)
    save(im, "noovertake")
    for key, both in (("nostop", True), ("nopark", False)):
        im = Image.new("RGB", (S, S), GREY)
        d = ImageDraw.Draw(im)
        d.ellipse((6, 6, S - 7, S - 7), fill=RED)
        d.ellipse((30, 30, S - 31, S - 31), fill=BLUE)
        d.line((52, 52, S - 52, S - 52), fill=RED, width=24)
        if both:
            d.line((S - 52, 52, 52, S - 52), fill=RED, width=24)
        save(im, key)
    im, d = tri()                                               # deer
    d.ellipse((92, 138, 164, 170), fill=BLACK)
    d.polygon([(150, 146), (172, 108), (184, 112), (166, 156)], fill=BLACK)
    d.ellipse((168, 98, 194, 116), fill=BLACK)
    for x0, x1 in ((100, 86), (112, 110), (150, 150), (160, 172)):
        d.line((x0, 164, x1, 200), fill=BLACK, width=7)
    for dx in (0, 10):
        d.line((176 + dx, 100, 172 + dx, 74), fill=BLACK, width=4)
        d.line((174 + dx, 86, 164 + dx, 76), fill=BLACK, width=3)
    save(im, "w_deer")
    im, d = tri()
    d.line((70, 186, 100, 186), fill=BLACK, width=10)
    d.arc((98, 156, 158, 216), 180, 360, fill=BLACK, width=10)
    d.line((156, 186, 186, 186), fill=BLACK, width=10)
    save(im, "w_bump")
    im, d = tri()
    d.arc((70, 160, 122, 216), 180, 360, fill=BLACK, width=9)
    d.arc((120, 160, 172, 216), 180, 360, fill=BLACK, width=9)
    d.line((62, 188, 74, 188), fill=BLACK, width=9)
    d.line((170, 188, 192, 188), fill=BLACK, width=9)
    save(im, "w_uneven")
    im, d = tri()
    d.rounded_rectangle((104, 104, 152, 150), radius=8, fill=BLACK)
    d.rectangle((112, 112, 144, 126), fill=WHITE)
    for x0 in (104, 140):
        d.line((x0 + 4, 152, x0 - 8, 170, x0 + 8, 186, x0 - 4, 202), fill=BLACK, width=6)
    save(im, "w_slip")
    im, d = tri()
    for k in range(4):
        x0 = 78 + k * 26
        d.rectangle((x0, 140, x0 + 8, 196), fill=BLACK)
    d.rectangle((70, 150, 186, 160), fill=BLACK)
    d.rectangle((70, 172, 186, 182), fill=BLACK)
    save(im, "w_rail")
    im, d = tri()
    d.rectangle((84, 140, 170, 176), fill=BLACK)
    d.rectangle((150, 116, 172, 142), fill=BLACK)
    d.rectangle((92, 122, 104, 142), fill=BLACK)
    for x0 in (92, 122, 152):
        d.ellipse((x0, 170, x0 + 22, 192), fill=BLACK)
    save(im, "w_train")
    for side in ("l", "r"):
        im, d = tri()
        pts = [(S / 2 + 6, 196), (S / 2 + 6, 140), (S / 2 - 22, 104)]
        if side == "r":
            pts = [(S - x, y) for x, y in pts]
        d.line(pts, fill=BLACK, width=13, joint="curve")
        save(im, "w_curve_" + side)
        im, d = tri()
        pts = [(S / 2 + 18, 198), (S / 2 + 18, 172), (S / 2 - 16, 142), (S / 2 - 16, 106)]
        if side == "r":
            pts = [(S - x, y) for x, y in pts]
        d.line(pts, fill=BLACK, width=12, joint="curve")
        save(im, "w_dcurve_" + side)
        Image.open(os.path.join(TEX, "det_chevron_%s_diff.png" % side)).save(os.path.join(TEX, "det_sg_chev_%s_diff.png" % side))
    im, d = tri()
    d.rectangle((120, 96, 136, 164), fill=BLACK)
    d.ellipse((118, 174, 138, 194), fill=BLACK)
    save(im, "w_danger")
    im, d = tri()
    person(d, S / 2, 100)
    save(im, "w_ped")
    im, d = tri()
    person(d, S / 2 - 22, 112, 0.8)
    person(d, S / 2 + 22, 104, 0.9)
    save(im, "w_children")
    Image.open(os.path.join(TEX, "det_sign_crossing_diff.png")).save(os.path.join(TEX, "det_sg_i_ped_diff.png"))
    im = Image.new("RGB", (S, S), GREY)
    d = ImageDraw.Draw(im)
    d.rectangle((8, 8, S - 9, S - 9), fill=BLUE, outline=WHITE, width=8)
    f = _fit_font("P", 150, 170)
    b = d.textbbox((0, 0), "P", font=f)
    d.text(((S - (b[2] - b[0])) / 2 - b[0], (S - (b[3] - b[1])) / 2 - b[1]), "P", font=f, fill=WHITE)
    save(im, "i_park")
    im = Image.new("RGB", (768, 256), BLUE)
    d = ImageDraw.Draw(im)
    d.rectangle((8, 8, 759, 247), outline=WHITE, width=10)
    d.line((90, 128, 250, 128), fill=WHITE, width=26)
    d.polygon([(250, 78), (330, 128), (250, 178)], fill=WHITE)
    for y0 in (86, 146):
        d.rectangle((380, y0, 700, y0 + 26), fill=WHITE)
    save(im, "i_dir")
    # roadside advertising board (Mapillary object--sign--advertisement): neutral, no real brand
    im = Image.new("RGB", (512, 320), (240, 238, 230))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 511, 319), outline=(90, 90, 90), width=8)
    d.rectangle((24, 24, 488, 120), fill=(200, 60, 40))
    d.rectangle((24, 140, 240, 296), fill=(40, 90, 150))
    for y0 in (150, 190, 230, 270):
        d.rectangle((262, y0, 488, y0 + 18), fill=(120, 120, 120))
    im.save(os.path.join(TEX, "det_adboard_diff.png"))


# ------------------------------------------------------------------ real house colours, lamps, cars
import house_palette as HP                                    # noqa: E402
for _i in range(len(HP.WALLS)):
    SIZES["wall_c%d" % _i] = SIZES["wall_white"]
for _i in range(len(HP.ROOFS)):
    SIZES["roof_c%d" % _i] = SIZES["roof_clay"]


def make_house_palette():
    """plaster / roof tiles in the palette colours: the scan's light-dark structure times the colour"""
    w = np.asarray(Image.open(os.path.join(TEX, "det_wall_white_diff.png")).convert("L"), np.float32)
    w = 1.0 + (w / w.mean() - 1.0) * 0.8
    for i, (_, c) in enumerate(HP.WALLS):
        a = np.array(c, np.float32)[None, None, :] * w[..., None] * 0.86      # like the other walls: not pure bright
        Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(os.path.join(TEX, "det_wall_c%d_diff.png" % i))
    r = np.asarray(Image.open(os.path.join(TEX, "det_roof_clay_diff.png")).convert("L"), np.float32)
    r = 1.0 + (r / r.mean() - 1.0) * 1.0
    for i, (_, c) in enumerate(HP.ROOFS):
        a = np.array(c, np.float32)[None, None, :] * r[..., None] * 0.9
        Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(os.path.join(TEX, "det_roof_c%d_diff.png" % i))
    # lit windows (glow at night through the CSP config), lamp heads, parked cars
    Image.open(os.path.join(TEX, "det_window_diff.png")).save(os.path.join(TEX, "det_window_lit_diff.png"))
    _plain(os.path.join(TEX, "det_lamp_diff.png"), (226, 222, 205))
    cols = [(232, 232, 230), (30, 30, 34), (130, 132, 136), (176, 22, 30), (28, 52, 110), (196, 198, 200), (60, 84, 60),
            (120, 96, 70)]
    im = Image.new("RGB", (256, 64), (20, 20, 22))
    d = ImageDraw.Draw(im)
    for k, c in enumerate(cols):
        d.rectangle((k * 32, 0, k * 32 + 31, 31), fill=c)
    d.rectangle((0, 32, 31, 63), fill=(34, 42, 52))            # glass
    d.rectangle((32, 32, 63, 63), fill=(18, 18, 20))           # tyres
    for k, c in enumerate(((22, 22, 25), (150, 152, 156), (226, 230, 234), (150, 16, 18), (236, 236, 228), (74, 76, 80))):
        d.rectangle((64 + k * 32, 32, 95 + k * 32, 63), fill=c)      # arches / grille, rims, head, tail, plate, trim
    im.save(os.path.join(TEX, "det_car_diff.png"))


# ------------------------------------------------------------------ town signs (Ajka - Devecser map: roundabouts,
# cycle paths, junction boards). Painted here, placed where Mapillary detected them.
MLY_SIGNS.update({
    "regulatory--roundabout": "r_roundabout", "regulatory--keep-right": "r_keepright",
    "regulatory--go-straight-or-turn": "r_straight", "regulatory--go-straight": "r_straight",
    "regulatory--turn-left": "r_left", "regulatory--turn-right": "r_right",
    "regulatory--bicycles-only": "r_bike", "regulatory--shared-path-pedestrians-and-bicycles": "r_bikeped",
    "regulatory--dual-path-bicycles-and-pedestrians": "r_bikeped", "regulatory--dual-path-pedestrians-and-bicycles": "r_bikeped",
    "regulatory--no-bicycles-tractors-or-carts": "r_noslow", "regulatory--weight-limit": "r_weight",
    "regulatory--no-heavy-goods-vehicles": "r_notruck",
    "warning--roundabout": "w_roundabout", "warning--traffic-signals": "w_signals", "warning--bicycles-crossing": "w_bike",
    "information--highway-interchange": "i_interchange",
})


def _sign_faces_town():
    S = 256
    RED, WHITE, BLACK, BLUE, GREY, GREEN = (200, 22, 32), (246, 246, 242), (20, 20, 20), (0, 82, 160), (150, 150, 150), (0, 110, 70)

    def save(im, key):
        im.save(os.path.join(TEX, "det_sg_%s_diff.png" % key))

    def disc():
        im = Image.new("RGB", (S, S), GREY)
        d = ImageDraw.Draw(im)
        d.ellipse((6, 6, S - 7, S - 7), fill=WHITE)
        d.ellipse((14, 14, S - 15, S - 15), fill=BLUE)
        return im, d

    def tri():
        im = Image.new("RGB", (S, S), GREY)
        d = ImageDraw.Draw(im)
        d.polygon([(S / 2, 12), (S - 8, S - 22), (8, S - 22)], fill=RED)
        d.polygon([(S / 2, 52), (S - 46, S - 44), (46, S - 44)], fill=WHITE)
        return im, d

    def ring():
        im = Image.new("RGB", (S, S), GREY)
        d = ImageDraw.Draw(im)
        d.ellipse((6, 6, S - 7, S - 7), fill=RED)
        d.ellipse((34, 34, S - 35, S - 35), fill=WHITE)
        return im, d

    def arrow(d, x0, y0, x1, y1, col=WHITE, w=22, head=34):
        ang = math.atan2(y1 - y0, x1 - x0)
        bx, by = x1 - head * math.cos(ang), y1 - head * math.sin(ang)
        d.line((x0, y0, bx, by), fill=col, width=w)
        px, py = -math.sin(ang), math.cos(ang)
        d.polygon([(x1, y1), (bx + px * head * 0.75, by + py * head * 0.75), (bx - px * head * 0.75, by - py * head * 0.75)], fill=col)

    def bike(d, cx, cy, sc, col):
        r = 20 * sc
        for dx in (-30 * sc, 30 * sc):
            d.ellipse((cx + dx - r, cy - r, cx + dx + r, cy + r), outline=col, width=max(3, int(5 * sc)))
        w = max(3, int(5 * sc))
        d.line((cx - 30 * sc, cy, cx - 8 * sc, cy - 30 * sc, cx + 18 * sc, cy - 30 * sc, cx + 30 * sc, cy), fill=col, width=w)
        d.line((cx - 8 * sc, cy - 30 * sc, cx + 4 * sc, cy, cx - 30 * sc, cy), fill=col, width=w)
        d.line((cx + 18 * sc, cy - 30 * sc, cx + 14 * sc, cy - 42 * sc, cx + 26 * sc, cy - 44 * sc), fill=col, width=w)
        d.line((cx - 14 * sc, cy - 36 * sc, cx - 2 * sc, cy - 36 * sc), fill=col, width=w)

    im, d = disc()                                               # roundabout: three arrows chasing each other
    c = S / 2
    for k in range(3):
        a0 = math.radians(k * 120 - 80)
        d.arc((c - 62, c - 62, c + 62, c + 62), k * 120 - 80, k * 120 + 5, fill=WHITE, width=20)
        a1 = math.radians(k * 120 + 5)
        ex, ey = c + 62 * math.cos(a1), c + 62 * math.sin(a1)
        tx_, ty_ = -math.sin(a1), math.cos(a1)
        d.polygon([(ex + tx_ * 34, ey + ty_ * 34), (ex + math.cos(a1) * 26, ey + math.sin(a1) * 26),
                   (ex - math.cos(a1) * 26, ey - math.sin(a1) * 26)], fill=WHITE)
    save(im, "r_roundabout")
    im, d = disc(); arrow(d, 80, 70, 176, 182); save(im, "r_keepright")
    im, d = disc(); arrow(d, c, 204, c, 52); save(im, "r_straight")
    im, d = disc(); d.line((150, 200, 150, 128), fill=WHITE, width=22); arrow(d, 160, 128, 56, 128); save(im, "r_left")
    im, d = disc(); d.line((106, 200, 106, 128), fill=WHITE, width=22); arrow(d, 96, 128, 200, 128); save(im, "r_right")
    im, d = disc(); bike(d, c, c + 16, 1.25, WHITE); save(im, "r_bike")
    im, d = disc()
    bike(d, c, c + 56, 0.95, WHITE)
    d.ellipse((c - 9, 46, c + 9, 64), fill=WHITE)
    d.line((c, 66, c - 2, 104), fill=WHITE, width=9)
    d.line((c - 2, 104, c - 14, 132), fill=WHITE, width=8)
    d.line((c - 2, 104, c + 12, 132), fill=WHITE, width=8)
    d.line((c - 1, 76, c - 16, 94), fill=WHITE, width=6)
    d.line((c - 1, 76, c + 16, 92), fill=WHITE, width=6)
    save(im, "r_bikeped")
    im, d = ring(); bike(d, c, c + 14, 1.0, BLACK); save(im, "r_noslow")
    im, d = ring()
    f = _fit_font("7,5t", 150, 90)
    b = d.textbbox((0, 0), "7,5t", font=f)
    d.text(((S - (b[2] - b[0])) / 2 - b[0], (S - (b[3] - b[1])) / 2 - b[1]), "7,5t", font=f, fill=BLACK)
    save(im, "r_weight")
    im, d = ring()                                               # no lorries
    d.rectangle((70, 104, 150, 156), fill=BLACK)
    d.rectangle((152, 122, 186, 156), fill=BLACK)
    for x0 in (82, 122, 160):
        d.ellipse((x0, 148, x0 + 22, 170), fill=BLACK)
    save(im, "r_notruck")
    im, d = tri()                                                # roundabout ahead
    for k in range(3):
        d.arc((c - 34, 122, c + 34, 190), k * 120 - 70, k * 120 + 10, fill=BLACK, width=11)
        a1 = math.radians(k * 120 + 10)
        ex, ey = c + 34 * math.cos(a1), 156 + 34 * math.sin(a1)
        d.polygon([(ex - math.sin(a1) * 18, ey + math.cos(a1) * 18), (ex + math.cos(a1) * 13, ey + math.sin(a1) * 13),
                   (ex - math.cos(a1) * 13, ey - math.sin(a1) * 13)], fill=BLACK)
    save(im, "w_roundabout")
    im, d = tri()                                                # traffic signals ahead
    d.rounded_rectangle((c - 17, 96, c + 17, 204), radius=8, fill=BLACK)
    for y0, col in ((102, (220, 30, 30)), (136, (240, 190, 20)), (170, (30, 160, 60))):
        d.ellipse((c - 12, y0, c + 12, y0 + 24), fill=col)
    save(im, "w_signals")
    im, d = tri(); bike(d, c, 172, 0.85, BLACK); save(im, "w_bike")
    # junction board on the main road: green panel, white frame, road numbers and arrows
    im = Image.new("RGB", (S * 2, S), GREEN)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, 2 * S - 9, S - 9), radius=18, outline=WHITE, width=8)
    arrow(d, 256, 226, 256, 50, w=20, head=34)
    arrow(d, 256, 140, 400, 140, w=18, head=30)
    f = _fit_font("Ajka", 150, 62)
    d.text((40, 54), "Ajka", font=f, fill=WHITE)
    d.rounded_rectangle((40, 140, 120, 196), radius=8, fill=(20, 60, 150), outline=WHITE, width=4)
    f2 = _fit_font("8", 50, 46)
    d.text((70, 146), "8", font=f2, fill=WHITE)
    im.save(os.path.join(TEX, "det_sg_i_interchange_diff.png"))
