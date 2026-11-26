"""
carmodels.py - the driver's own cars, parked: Skoda Superb II Combi 2009 (white), Skoda Octavia II RS Combi 2006
(blue), Audi A6 C6 Avant (black), Lexus GS300 1994 (grey), Lexus IS200 (grey). Static, no logos.

Shapes from blueprints (side, front and rear views; getoutlines.com, CC BY 4.0: "2009 Audi A6 C6 (Typ 4F) Avant",
"1993 Lexus GS 300 Sedan", "2011 Skoda Superb Combi", "2007 Skoda Octavia Scout") and the makers' dimensions; the
Lexus IS200 from its dimensions. Everything here is modelled and drawn by this script.

  body     lofted from cross-sections: 1 cm apart at the nose and the tail, 3.5 cm along the middle, 37 points
           round; the nose and the tail rounded in plan (superellipse), the shoulder a crisp crease, a crowned
           roof and bonnet, the greenhouse leaning in
  details  four drawn textures (side, top, front, rear; 2048 x 2048 atlas) projected on the body by the face's
           direction: windows with their frames, the seats behind them, door gaps, handles, the lamps (lens,
           reflectors, projectors, LED lines), the grille, the bumpers' intakes, the shut lines
  3-D      grille and intakes recessed, number plates, wheels (tyre with a bulging sidewall, rim with real spokes,
           lug nuts, brake disc and caliper behind), wheel arches cut out with liners and a lip, mirrors (housing,
           glass, indicator), roof rails with feet, exhaust tips, a collision box inside

  mesh(key) -> {part: (V, F, UV)}   local: x forward (front bumper at +L/2), y left, z up, ground at z = 0
  place(B, key, p, yaw), make_textures(tex_dir), MATERIALS
"""
import math

import numpy as np

T = 2048                                   # atlas size
# atlas regions (pixels): side 0..640, top 640..1280, front / rear 1280..1920 (halves), solids 1920..2048
R_SIDE, R_TOP, R_FR, R_SOL = (0, 0, 2048, 640), (0, 640, 2048, 1280), (0, 1280, 2048, 1920), (0, 1920, 2048, 2048)
SOLIDS = ["paint", "black", "chrome", "silver", "tyre", "rim", "rim_dark", "disc", "caliper", "glass", "lens", "red",
          "amber", "plastic", "plate", "interior"]

MODELS = {}


def _m(key, **kw):
    kw["key"] = key
    MODELS[key] = kw


# ------------------------------------------------------------------ Audi A6 C6 Avant (blueprint 2009, Typ 4F)
_m("a6", name="Audi A6 C6 Avant", L=4.933, paint=(14, 14, 17), rails="silver", estate=True, trim="chrome",
   wheels=dict(df=1.00, wb=2.842, r=0.326, tw=0.245, rim=0.216, spokes=7, style="star"),
   top=[(0, .43), (.05, .60), (.10, .71), (.20, .81), (.30, .846), (.50, .89), (.80, .941), (1.0, .969), (1.2, .995),
        (1.40, 1.012), (1.50, 1.087), (1.70, 1.201), (1.90, 1.299), (2.10, 1.381), (2.30, 1.426), (2.50, 1.451),
        (2.80, 1.470), (3.20, 1.470), (3.60, 1.454), (4.00, 1.429), (4.20, 1.41), (4.30, 1.362), (4.50, 1.232),
        (4.70, 1.074), (4.80, .995), (4.86, .93), (4.90, .80), (4.933, .62)],
   bot=[(0, .27), (.10, .23), (.40, .21), (.70, .24), (1.4, .22), (3.4, .22), (4.2, .24), (4.6, .27), (4.80, .30),
        (4.933, .36)],
   belt=[(0, .70), (1.40, .99), (1.62, .995), (2.9, 1.01), (3.45, 1.02), (4.45, 1.04), (4.75, 1.02), (4.933, .95)],
   shoulder=[(0, .55), (.4, .74), (1.0, .84), (2.5, .86), (4.0, .88), (4.6, .89), (4.933, .80)],
   Wmax=0.927, front_round=(0.45, 2.4), rear_round=(0.32, 2.2),
   Wtop=[(0, .55), (.3, .80), (1.4, .84), (1.50, .80), (2.3, .60), (2.6, .575), (4.2, .565), (4.45, .62),
         (4.75, .70), (4.933, .72)],
   dlo=[(1.60, 1.00), (2.27, 1.375), (4.22, 1.37), (4.30, 1.33), (4.53, 1.05), (4.45, 1.04), (3.45, 1.022),
        (2.9, 1.012)],
   pillars=[(2.86, 2.95), (3.42, 3.50)], windshield=(1.47, 2.30), rearwin=(4.26, 4.76),
   gaps=[[(1.52, .985), (1.51, .62), (1.55, .42), (1.60, .30)], [(2.90, 1.0), (2.92, .30)],
         [(3.46, 1.02), (3.47, .86), (3.40, .62), (3.42, .30)], [(4.30, 1.33), (4.55, 1.0), (4.62, .92), (4.76, .63)]],
   handles=[(2.56, .875), (3.56, .88)], sill=(1.45, 3.40, .255), crease_line=True,
   side_lamps=dict(head=[(.06, .62), (.48, .70), (.44, .775), (.10, .755)],
                   tail=[(4.58, .86), (4.90, .89), (4.91, .965), (4.62, .955)],
                   fog=[(.02, .30), (.24, .30), (.24, .42), (.03, .42)]),
   front=dict(head=[(.46, .60), (.84, .62), (.90, .70), (.86, .76), (.50, .745)], head_proj=[(.60, .68, .055), (.76, .685, .04)],
              drl=[(.50, .615), (.85, .632)],
              grille=[(0, .29), (.30, .29), (.36, .62), (.36, .70), (.32, .73), (0, .73)], grille_style="audi",
              plate=.385, intakes=[[(.48, .27), (.84, .27), (.84, .42), (.52, .42)]], fogs=[(.72, .345, .045)],
              lip=.25, washers=True),
   rear=dict(tail=[(.40, .80), (.88, .80), (.90, .97), (.42, .965)], tail_split=.585, plate=.70, plate_recess=True,
             bumper=(.30, .56), diffuser=(.28, .36), exhaust=[(.55, .37, .05)], exhaust_twin=True,
             chrome_strip=(.83, .42), reflector=[(.70, .46), (.84, .48)]))

# ------------------------------------------------------------------ Lexus GS300 (S140, 1993 blueprint)
_m("gs300", name="Lexus GS300 1994", L=4.950, paint=(126, 128, 132), rails=None, estate=False, trim="chrome",
   wheels=dict(df=0.965, wb=2.78, r=0.325, tw=0.215, rim=0.203, spokes=6, style="star"),
   top=[(0, 0.48), (0.06, 0.62), (0.15, 0.742), (0.25, 0.79), (0.35, 0.829), (0.45, 0.857), (0.55, 0.88), 
        (0.65, 0.897), (0.75, 0.915), (0.85, 0.93), (0.95, 0.943), (1.05, 0.955), (1.15, 0.965), (1.25, 0.975), 
        (1.35, 0.984), (1.45, 1.01), (1.55, 1.05), (1.65, 1.106), (1.75, 1.161), (1.85, 1.217), (1.95, 1.268), 
        (2.05, 1.314), (2.15, 1.349), (2.25, 1.373), (2.35, 1.389), (2.45, 1.399), (2.55, 1.406), (2.65, 1.412), 
        (2.75, 1.416), (2.85, 1.418), (2.95, 1.418), (3.05, 1.416), (3.15, 1.414), (3.25, 1.41), (3.35, 1.404), 
        (3.45, 1.395), (3.55, 1.379), (3.65, 1.358), (3.75, 1.332), (3.85, 1.302), (3.95, 1.266), (4.05, 1.224), 
        (4.15, 1.177), (4.25, 1.126), (4.35, 1.09), (4.45, 1.068), (4.55, 1.06), (4.65, 1.053), (4.75, 1.029), 
        (4.85, 0.991), (4.92, 0.88), (4.95, 0.62)],
   bot=[(0, .30), (.15, .24), (.60, .22), (1.4, .20), (3.6, .20), (4.4, .25), (4.95, .36)],
   belt=[(0, .70), (1.45, .90), (1.58, .925), (2.7, .935), (3.70, .95), (4.3, .97), (4.95, .90)],
   shoulder=[(0, .56), (.5, .72), (1.2, .78), (2.5, .78), (4.0, .80), (4.95, .78)],
   Wmax=0.897, front_round=(0.42, 2.6), rear_round=(0.40, 2.4),
   Wtop=[(0, .55), (.3, .78), (1.45, .80), (1.55, .78), (2.4, .60), (3.5, .60), (3.75, .66), (4.3, .80),
         (4.7, .80), (4.95, .70)],
   dlo=[(1.58, .935), (2.12, 1.345), (3.52, 1.345), (3.68, 1.30), (3.72, .955), (2.7, .94)],
   pillars=[(2.68, 2.77)], windshield=(1.48, 2.40), rearwin=(3.62, 4.30),
   gaps=[[(1.53, .93), (1.54, .50), (1.60, .30)], [(2.69, .94), (2.70, .29)],
         [(3.72, .955), (3.66, .70), (3.52, .55), (3.50, .30)], [(4.33, 1.07), (4.36, 1.0)], [(4.80, .95), (4.86, .70)]],
   handles=[(2.52, .83), (3.58, .835)], sill=(1.45, 3.45, .245), crease_line=False, side_strip=(.51, .55),
   side_lamps=dict(head=[(.03, .61), (.32, .655), (.30, .715), (.06, .705)],
                   tail=[(4.70, .73), (4.95, .76), (4.95, .91), (4.74, .92)],
                   fog=[(.02, .36), (.18, .36), (.18, .42), (.02, .42)]),
   front=dict(head=[(.40, .58), (.82, .585), (.86, .665), (.40, .665)], head_proj=[(.55, .625, .04), (.70, .625, .04)],
              amber=[(.80, .585), (.86, .665)],
              grille=[(0, .58), (.36, .58), (.37, .67), (0, .67)], grille_style="hbars",
              plate=.355, intakes=[[(0, .28), (.32, .28), (.30, .35), (0, .35)]], fogs=[(.64, .38, .05)],
              lip=.27, rub_strip=(.47, .50)),
   rear=dict(tail=[(0, .72), (.86, .72), (.90, .86), (0, .86)], tail_band=True, plate=.56, plate_recess=False,
             bumper=(.30, .55), exhaust=[(.45, .32, .04)], rub_strip=(.44, .47)))

# ------------------------------------------------------------------ Lexus IS200 (XE10; dimensions)
_m("is200", name="Lexus IS200", L=4.400, paint=(104, 106, 110), rails=None, estate=False, trim="chrome",
   wheels=dict(df=0.80, wb=2.67, r=0.312, tw=0.215, rim=0.216, spokes=5, style="split"),
   top=[(0, .46), (.05, .62), (.10, .70), (.25, .77), (.60, .82), (1.00, .86), (1.30, .91), (1.40, .95),
        (1.70, 1.15), (2.00, 1.33), (2.20, 1.39), (2.50, 1.405), (2.95, 1.39), (3.20, 1.33), (3.45, 1.16),
        (3.65, 1.03), (3.80, 1.005), (4.20, .995), (4.33, .96), (4.38, .88), (4.40, .62)],
   bot=[(0, .28), (.15, .22), (.50, .20), (1.2, .18), (3.4, .19), (4.0, .24), (4.40, .34)],
   belt=[(0, .70), (1.30, .90), (1.45, .925), (2.4, .945), (3.3, .975), (3.7, .99), (4.40, .90)],
   shoulder=[(0, .56), (.4, .72), (1.0, .78), (2.5, .79), (3.8, .82), (4.40, .78)],
   Wmax=0.86, front_round=(0.40, 2.4), rear_round=(0.36, 2.4),
   Wtop=[(0, .55), (.3, .74), (1.3, .76), (1.45, .74), (2.2, .57), (2.95, .57), (3.25, .63), (3.7, .76),
         (4.2, .76), (4.40, .68)],
   dlo=[(1.52, .93), (2.18, 1.345), (2.98, 1.35), (3.15, 1.30), (3.42, .985), (2.4, .95)],
   pillars=[(2.38, 2.47)], windshield=(1.42, 2.18), rearwin=(3.20, 3.65),
   gaps=[[(1.42, .92), (1.44, .50), (1.50, .30)], [(2.43, .95), (2.45, .29)],
         [(3.40, .98), (3.32, .70), (3.28, .55), (3.30, .30)], [(3.75, 1.0), (3.80, .98)], [(4.28, .96), (4.34, .70)]],
   handles=[(2.20, .85), (3.12, .865)], sill=(1.35, 3.25, .23), crease_line=True,
   side_lamps=dict(head=[(.05, .60), (.32, .67), (.30, .73), (.08, .71)],
                   tail=[(4.10, .80), (4.40, .82), (4.40, .92), (4.18, .93)],
                   fog=[(.02, .32), (.16, .32), (.16, .40), (.02, .40)]),
   front=dict(head=[(.36, .59), (.76, .61), (.80, .71), (.42, .705)], head_proj=[(.49, .655, .055), (.66, .662, .048)],
              grille=[(0, .55), (.17, .55), (.20, .64), (0, .64)], grille_style="mesh",
              plate=.425, intakes=[[(0, .28), (.46, .28), (.42, .42), (0, .42)]], fogs=[(.62, .35, .042)],
              lip=.25),
   rear=dict(tail=[(.42, .69), (.90, .68), (.91, .88), (.46, .89)], chrono=[(.56, .78, .065), (.76, .78, .065)],
             plate=.62, plate_recess=True, bumper=(.30, .55), exhaust=[(.50, .31, .04)]))

# ------------------------------------------------------------------ Skoda Superb II Combi (2011 side photo, 2008 sedan front)
_m("superb", name="Skoda Superb II Combi 2009", L=4.838, paint=(236, 236, 232), rails="silver", estate=True, trim="chrome",
   wheels=dict(df=0.93, wb=2.761, r=0.318, tw=0.225, rim=0.216, spokes=10, style="thin"),
   top=[(0, 0.46), (0.05, 0.62), (0.1, 0.72), (0.25, 0.782), (0.35, 0.825), (0.45, 0.847), (0.55, 0.872), 
        (0.65, 0.894), (0.75, 0.912), (0.85, 0.928), (0.95, 0.943), (1.05, 0.957), (1.15, 0.966), (1.25, 0.978), 
        (1.35, 1.007), (1.45, 1.054), (1.55, 1.112), (1.65, 1.166), (1.75, 1.22), (1.85, 1.272), (1.95, 1.317), 
        (2.05, 1.345), (2.15, 1.359), (2.25, 1.372), (2.35, 1.387), (2.45, 1.404), (2.55, 1.415), (2.65, 1.421), 
        (2.75, 1.425), (2.85, 1.428), (2.95, 1.432), (3.05, 1.432), (3.15, 1.429), (3.25, 1.425), (3.35, 1.424), 
        (3.45, 1.421), (3.55, 1.414), (3.65, 1.403), (3.75, 1.395), (3.85, 1.379), (3.95, 1.367), (4.05, 1.354), 
        (4.15, 1.319), (4.25, 1.268), (4.35, 1.198), (4.45, 1.138), (4.55, 1.069), (4.65, 0.992), (4.82, 0.9), 
        (4.838, 0.62)],
   bot=[(0, .30), (.12, .24), (.50, .21), (1.4, .19), (3.5, .19), (4.3, .23), (4.838, .36)],
   belt=[(0, .70), (1.38, .96), (1.55, .975), (2.85, .995), (3.75, 1.02), (4.45, 1.04), (4.838, .95)],
   shoulder=[(0, .56), (.4, .73), (1.0, .83), (2.5, .85), (4.0, .88), (4.838, .82)],
   Wmax=0.908, front_round=(0.42, 2.4), rear_round=(0.30, 2.2),
   Wtop=[(0, .55), (.3, .78), (1.35, .82), (1.45, .80), (2.30, .62), (2.6, .60), (4.1, .59), (4.25, .63),
         (4.70, .72), (4.838, .74)],
   dlo=[(1.55, .98), (2.30, 1.37), (4.10, 1.37), (4.22, 1.31), (4.50, 1.05), (3.80, 1.022), (2.85, 1.0)],
   pillars=[(2.84, 2.93), (3.74, 3.82)], windshield=(1.40, 2.30), rearwin=(4.22, 4.70),
   gaps=[[(1.55, .97), (1.54, .62), (1.58, .42), (1.62, .30)], [(2.88, 1.0), (2.90, .30)],
         [(3.78, 1.02), (3.79, .86), (3.70, .62), (3.72, .30)], [(4.46, 1.33), (4.64, 1.0), (4.70, .92), (4.78, .62)]],
   handles=[(2.52, .87), (3.48, .875)], sill=(1.45, 3.55, .24), crease_line=True,
   side_lamps=dict(head=[(.05, .63), (.42, .71), (.38, .79), (.08, .76)],
                   tail=[(4.55, .78), (4.82, .80), (4.83, 1.00), (4.62, 1.02)],
                   fog=[(.02, .31), (.20, .31), (.20, .41), (.02, .41)]),
   front=dict(head=[(.40, .60), (.80, .625), (.88, .70), (.84, .78), (.46, .745)], head_proj=[(.57, .68, .055), (.73, .69, .045)],
              grille=[(0, .50), (.30, .50), (.34, .67), (.30, .71), (0, .71)], grille_style="vbars",
              plate=.385, intakes=[[(0, .27), (.46, .27), (.44, .375), (0, .375)]], fogs=[(.66, .355, .05)],
              lip=.25),
   rear=dict(tail=[(.46, .76), (.88, .74), (.92, .98), (.70, 1.0), (.66, .86), (.48, .87)], tail_split=.62,
             plate=.53, plate_recess=True, bumper=(.30, .50), diffuser=(.28, .34), exhaust=[(.52, .31, .04)],
             chrome_strip=(.69, .30), reflector=[(.66, .40), (.82, .42)]))

# ------------------------------------------------------------------ Skoda Octavia II RS Combi (Scout 2007 side, 1Z front)
_m("octavia", name="Skoda Octavia II RS Combi 2006", L=4.572, paint=(28, 82, 168), rails="black", estate=True, trim="black",
   wheels=dict(df=0.88, wb=2.578, r=0.318, tw=0.225, rim=0.229, spokes=5, style="twin"),
   top=[(0, 0.44), (0.05, 0.6), (0.1, 0.69), (0.15, 0.751), (0.25, 0.796), (0.35, 0.825), (0.45, 0.848), 
        (0.55, 0.87), (0.65, 0.89), (0.75, 0.907), (0.85, 0.923), (0.95, 0.932), (1.05, 0.937), (1.15, 0.958), 
        (1.25, 0.997), (1.35, 1.057), (1.45, 1.112), (1.55, 1.165), (1.65, 1.216), (1.75, 1.264), (1.85, 1.306), 
        (1.95, 1.336), (2.05, 1.352), (2.15, 1.363), (2.25, 1.378), (2.35, 1.393), (2.45, 1.406), (2.55, 1.412), 
        (2.65, 1.418), (2.75, 1.421), (2.85, 1.424), (2.95, 1.424), (3.05, 1.424), (3.15, 1.424), (3.25, 1.421), 
        (3.35, 1.418), (3.45, 1.414), (3.55, 1.411), (3.65, 1.396), (3.75, 1.377), (3.85, 1.359), (3.95, 1.333), 
        (4.05, 1.292), (4.15, 1.232), (4.25, 1.167), (4.35, 1.106), (4.45, 1.049), (4.5, 1.001), (4.54, 0.95), 
        (4.56, 0.88), (4.572, 0.6)],
   bot=[(0, .26), (.12, .20), (.50, .17), (1.3, .155), (3.3, .155), (4.0, .19), (4.572, .32)],
   belt=[(0, .68), (1.25, .93), (1.45, .955), (2.7, .975), (3.60, 1.0), (4.20, 1.02), (4.572, .93)],
   shoulder=[(0, .55), (.4, .71), (1.0, .81), (2.5, .83), (4.0, .86), (4.572, .80)],
   Wmax=0.885, front_round=(0.40, 2.4), rear_round=(0.30, 2.2),
   Wtop=[(0, .55), (.3, .76), (1.20, .79), (1.30, .77), (2.2, .60), (2.5, .58), (3.9, .57), (4.05, .61),
         (4.50, .69), (4.572, .71)],
   dlo=[(1.45, .96), (2.20, 1.35), (3.90, 1.35), (4.02, 1.30), (4.30, 1.03), (3.62, 1.002), (2.72, .978)],
   pillars=[(2.70, 2.79), (3.58, 3.66)], windshield=(1.25, 2.22), rearwin=(4.02, 4.50),
   gaps=[[(1.45, .95), (1.44, .60), (1.48, .40), (1.52, .29)], [(2.74, .98), (2.76, .28)],
         [(3.62, 1.0), (3.63, .85), (3.55, .60), (3.57, .28)], [(4.20, 1.31), (4.40, .99), (4.45, .90), (4.53, .60)]],
   handles=[(2.40, .85), (3.32, .86)], sill=(1.35, 3.30, .22), crease_line=True,
   side_lamps=dict(head=[(.05, .60), (.40, .68), (.36, .76), (.08, .73)],
                   tail=[(4.30, .78), (4.56, .80), (4.57, .98), (4.36, 1.0)],
                   fog=[(.02, .30), (.20, .30), (.22, .42), (.02, .42)]),
   front=dict(head=[(.38, .58), (.78, .605), (.84, .68), (.80, .75), (.44, .72)], head_proj=[(.54, .655, .055), (.70, .66, .045)],
              grille=[(0, .50), (.27, .50), (.31, .655), (.27, .69), (0, .69)], grille_style="honeycomb",
              plate=.42, intakes=[[(0, .26), (.36, .26), (.32, .41), (0, .41)], [(.46, .29), (.82, .29), (.78, .44), (.50, .44)]],
              fogs=[(.64, .365, .045)], lip=.23),
   rear=dict(tail=[(.48, .74), (.86, .72), (.90, .96), (.68, .975), (.50, .84)], tail_split=.60,
             plate=.53, plate_recess=True, bumper=(.28, .50), diffuser=(.26, .33), exhaust=[(.50, .29, .045)],
             reflector=[(.64, .39), (.80, .41)]))

MATERIALS = ["det_car_" + k for k in MODELS]


# ------------------------------------------------------------------ shape
def _f(tab, d):
    a = np.array(tab, float)
    return np.interp(d, a[:, 0], a[:, 1])


def _plan(m, d):
    """half width at d (plan view: the nose and the tail rounded as superellipses)"""
    W, L = m["Wmax"], m["L"]
    dr, p = m["front_round"]
    rr, q = m["rear_round"]
    f = 1.0
    if d < dr:
        f = min(f, (1 - (1 - d / dr) ** p) ** (1 / p))
    if L - d < rr:
        f = min(f, (1 - (1 - (L - d) / rr) ** q) ** (1 / q))
    return max(W * f, 0.015)


def _section(m, d):
    """half cross-section points (y >= 0, z), bottom centre .. top centre"""
    zb, zt = _f(m["bot"], d), _f(m["top"], d)
    W = _plan(m, d)
    s = min(1.0, W / 0.45)                                     # small sections at the ends: smaller offsets
    zbelt = min(_f(m["belt"], d), zt - 0.015)
    zsh = min(_f(m["shoulder"], d), zbelt - 0.03)
    zsh = max(zsh, zb + 0.06)
    zbelt = max(zbelt, zsh + 0.02)
    zt = max(zt, zbelt + 0.01)
    Wt = min(_f(m["Wtop"], d), W - 0.02 * s)
    Wb = W - 0.036 * s
    cabin = zt - zbelt > 0.10
    bow = 0.018 if cabin else 0.004
    z4, z6 = zb + 0.10 * s, zsh - 0.012 * s
    pts = [(0.0, zb), (0.55 * W, zb), (W - 0.09 * s, zb + 0.005), (W - 0.035 * s, zb + 0.035 * s), (W - 0.012 * s, z4)]
    pts += [(W - (0.010 - 0.009 * f) * s, z4 + (z6 - z4) * f) for f in (0.18, 0.34, 0.5, 0.66, 0.82)]
    pts += [(W, z6),
           (W - 0.003 * s, zsh + 0.010 * s), (W - 0.016 * s, zsh + 0.5 * (zbelt - zsh)), (W - 0.03 * s, zbelt - 0.008 * s),
           (Wb, zbelt)]
    for t in (0.25, 0.5, 0.75, 1.0):
        y = Wb + (Wt - Wb) * t + bow * math.sin(math.pi * t) * (1 if t < 1 else 0)
        z = zbelt + (zt - 0.03 - zbelt) * t
        pts.append((y, z))
    pts += [(Wt - 0.025 * s, zt - 0.012), (Wt * 0.75, zt - 0.003), (Wt * 0.4, zt), (0.0, zt + 0.002)]
    return pts


NH = len(_section(MODELS["a6"], 2.0))      # points per half section
GH0, GH1 = NH - 9, NH - 4                  # the greenhouse band (belt .. roof edge) in half-section indices


def _stations(m):
    L = m["L"]
    return np.unique(np.r_[np.arange(0, 0.5, 0.01), np.arange(0.5, L - 0.45, 0.035), np.arange(L - 0.45, L, 0.01), L])


# ------------------------------------------------------------------ texture coordinates per view
def _uv(px, py):
    return (px / T, 1.0 - py / T)


def side_px(m, d, z):
    x0, y0, x1, y1 = R_SIDE
    return (x0 + (d + 0.05) / (m["L"] + 0.10) * (x1 - x0), y1 - z / 1.6 * (y1 - y0))


def top_px(m, d, y):
    x0, y0, x1, y1 = R_TOP
    return (x0 + (d + 0.05) / (m["L"] + 0.10) * (x1 - x0), (y0 + y1) / 2 - y / 1.0 * (y1 - y0) / 2)


def end_px(rear, y, z):
    x0, y0, x1, y1 = R_FR
    xm = x0 + (x1 - x0) * (0.75 if rear else 0.25)
    return (xm + y / 1.0 * (x1 - x0) / 4, y1 - z / 1.6 * (y1 - y0))


def solid_uv(name):
    k = SOLIDS.index(name)
    return _uv(R_SOL[0] + 64 * k + 32, R_SOL[1] + 64)


# ------------------------------------------------------------------ mesh
def mesh(key):
    m = MODELS[key]
    L = m["L"]
    D = _stations(m)
    ns = len(D)
    G = np.zeros((ns, 2 * NH - 1, 3))
    for i, d in enumerate(D):
        sec = _section(m, d)
        ring = [(-y, z) for (y, z) in sec] + [(y, z) for (y, z) in sec[::-1][1:]]
        G[i, :, 0] = L / 2 - d
        G[i, :, 1] = [p[0] for p in ring]
        G[i, :, 2] = [p[1] for p in ring]
    _recess(m, G, D)
    _recess_windows(m, G, D)
    parts = {}
    grp = [1]

    def add(part, polys, uvfun, smooth=False):
        V, F, UV, idx_of = parts.setdefault(part, ([], [], [], {}))
        for poly in polys:
            g = 0 if smooth else grp[0]
            grp[0] += 1
            idx = []
            for P in poly:
                uv = uvfun(P)
                k = (round(float(P[0]), 4), round(float(P[1]), 4), round(float(P[2]), 4), round(uv[0], 4), round(uv[1], 4), g)
                if k not in idx_of:
                    idx_of[k] = len(V)
                    V.append((float(P[0]), float(P[1]), float(P[2])))
                    UV.append(uv)
                idx.append(idx_of[k])
            for j in range(1, len(idx) - 1):
                F.append((idx[0], idx[j], idx[j + 1]))
    w = m["wheels"]
    wheels_x = [L / 2 - w["df"], L / 2 - w["df"] - w["wb"]]
    r, ra = w["r"], w["r"] + 0.055
    nr = 2 * NH - 1
    fun = {"side": lambda P: _uv(*side_px(m, L / 2 - P[0], P[2])),
           "top": lambda P: _uv(*top_px(m, L / 2 - P[0], P[1])),
           "front": lambda P: _uv(*end_px(False, P[1], P[2])),
           "rear": lambda P: _uv(*end_px(True, -P[1], P[2]))}
    for i in range(ns - 1):
        for j in range(nr - 1):
            a, b, c, e = G[i, j], G[i, j + 1], G[i + 1, j + 1], G[i + 1, j]
            quad = [a, b, c, e]
            cen = (a + b + c + e) / 4
            n = np.cross(b - e, c - a)
            nl = np.linalg.norm(n)
            if nl < 1e-12:
                continue
            n = n / nl
            dc = L / 2 - cen[0]
            if abs(n[1]) > 0.35 and cen[2] < 0.9 and any(math.hypot(cen[0] - wx, cen[2] - r) < ra - 0.006 for wx in wheels_x):
                continue                                         # the wheel openings
            if n[2] < -0.6:
                add("dark", [quad], lambda P: solid_uv("black"), smooth=True)
                continue
            hh = j if j < NH - 1 else (2 * NH - 2) - (j + 1)             # half-section index of the face
            dr_ = (L - m["rearwin"][0] + 0.05) if m.get("estate") else m["rear_round"][0] + 0.06
            if GH0 <= hh < GH1 and m["windshield"][1] < dc < m["rearwin"][0] and abs(n[1]) > 0.2:
                view = "side"
            else:
                view = _view(n, dc, L, m["front_round"][0] + 0.06, dr_)
            add("body_" + view, [quad], fun[view], smooth=True)
    for i, rear in ((0, False), (ns - 1, True)):                 # close the first and last (tiny) sections
        ring = G[i]
        cpt = ring.mean(0)
        tris = [[cpt, ring[j + 1], ring[j]] if not rear else [cpt, ring[j], ring[j + 1]] for j in range(nr - 1)]
        add("body_end", tris, fun["rear" if rear else "front"], smooth=True)
    for wx in wheels_x:
        wi = int(np.argmin(np.abs(D - (L / 2 - wx))))
        wy = float(np.max(np.abs(G[wi, :, 1][G[wi, :, 2] < 0.9])))
        for sg in (-1, 1):
            _liner(add, wx, sg, wy, r, ra)
            _arch_lip(add, G, wi, wx, sg, r, ra)
            _wheel(add, wx, sg * (wy - 0.025), sg, w)
    _mirrors(add, m, G, D)
    _plates(add, m, G, D)
    _exhausts(add, m)
    if m.get("rails"):
        _rails(add, m, G, D)
    _grille3d(add, m, G, D)
    _trims(add, m, G, D)
    _handles3d(add, m, G, D)
    _wipers(add, m)
    _antenna(add, m)
    _bezels(add, m, G, D)
    _spoiler(add, m)
    _repeaters(add, m, G, D)
    out = {}
    for part, (V, F, UV, _) in parts.items():
        out[part] = (np.array(V, float), np.array(F, np.int64), np.array(UV, float))
    return out


def _view(n, d, L, df=0.5, dr=0.4):
    if n[0] > 0.33 and n[0] >= abs(n[1]) * 0.75 and d < df:
        return "front"
    if n[0] < -0.33 and -n[0] >= abs(n[1]) * 0.75 and d > L - dr:
        return "rear"
    if abs(n[1]) >= abs(n[2]) and abs(n[1]) >= abs(n[0]) * 0.8:
        return "side"
    if abs(n[2]) >= abs(n[0]):
        return "top"
    return "front" if n[0] > 0 else "rear"


def _inside(poly, y, z):
    P = np.asarray(poly, float)
    inside = False
    n = len(P)
    for i in range(n):
        y0, z0 = P[i]
        y1, z1 = P[(i + 1) % n]
        if (z0 > z) != (z1 > z):
            if y < y0 + (z - z0) * (y1 - y0) / (z1 - z0):
                inside = not inside
    return inside


def _full(poly):
    """a half outline starting on the centre line (y = 0) mirrored to the whole"""
    P = [tuple(p) for p in poly]
    return P + [(-y, z) for (y, z) in P[::-1] if y > 1e-6]


def _recess(m, G, D):
    """push the grille and the intakes 3-3.5 cm into the nose (the front-facing vertices inside their outlines)"""
    fr = m["front"]
    shapes = [(_full(fr["grille"]), 0.028, False)]
    for p in fr.get("intakes", ()):
        shapes.append((_full(p), 0.018, False) if p[0][0] == 0 else (p, 0.018, True))
    for i, d in enumerate(D):
        if d > 0.5:
            break
        wmax = np.abs(G[i, :, 1]).max()
        for j in range(G.shape[1]):
            y, z = G[i, j, 1], G[i, j, 2]
            if abs(y) > wmax - 0.03 or j in (0, G.shape[1] - 1):
                continue
            for poly, depth, half in shapes:
                if _inside(poly, abs(y) if half else y, z):
                    G[i, j, 0] -= depth
                    break


def _box(add, part, c, size, uv, yaw=0.0):
    sx, sy, sz = size
    c = np.asarray(c, float)
    ca, sa = math.cos(yaw), math.sin(yaw)
    P = []
    for az in (-1, 1):
        for ay in (-1, 1):
            for ax in (-1, 1):
                lx, ly = ax * sx / 2, ay * sy / 2
                P.append(c + np.array([lx * ca - ly * sa, lx * sa + ly * ca, az * sz / 2]))
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    add(part, [[P[a], P[b], P[c_], P[d]] for a, b, c_, d in faces], lambda Q: uv)


def _cyl(add, part, c, axis, rad, length, uv, n=14, cap=True, cap_part=None):
    """a tube along `axis` from c, `length` long; both sides drawn; capped at the far end"""
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    u = np.cross(axis, [0, 0, 1.0])
    if np.linalg.norm(u) < 1e-6:
        u = np.cross(axis, [1.0, 0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    c = np.asarray(c, float)
    ring0 = [c + (u * math.cos(t) + v * math.sin(t)) * rad for t in np.linspace(0, 2 * math.pi, n + 1)[:-1]]
    ring1 = [p + axis * length for p in ring0]
    q = []
    for k in range(n):
        quad = [ring0[k], ring0[(k + 1) % n], ring1[(k + 1) % n], ring1[k]]
        q += [quad, quad[::-1]]
    add(part, q, lambda P: uv)
    if cap:
        cp = cap_part or part
        tris = []
        for k in range(n):
            t = [c + axis * length, ring1[k], ring1[(k + 1) % n]]
            tris += [t, t[::-1]]
        add(cp, tris, lambda P: solid_uv(cp) if cp in SOLIDS else uv)


def _liner(add, wx, sg, wy, r, ra):
    y0, y1 = sg * (wy - 0.32), sg * (wy + 0.004)
    an = np.linspace(-0.3, math.pi + 0.3, 15)
    q = []
    for a0, a1 in zip(an[:-1], an[1:]):
        p0 = (wx + ra * math.cos(a0), r + ra * math.sin(a0))
        p1 = (wx + ra * math.cos(a1), r + ra * math.sin(a1))
        quad = [(p0[0], y0, p0[1]), (p1[0], y0, p1[1]), (p1[0], y1, p1[1]), (p0[0], y1, p0[1])]
        q += [quad, quad[::-1]]
        t = [(wx, y0, r), (wx + ra * math.cos(a0), y0, r + ra * math.sin(a0)), (wx + ra * math.cos(a1), y0, r + ra * math.sin(a1))]
        q += [t, t[::-1]]
    add("dark", q, lambda P: solid_uv("black"))


def _arch_lip(add, G, wi, wx, sg, r, ra):
    """the arch's edge: a rolled lip, painted, 2.5 cm wide, following the body side"""
    sec = G[wi, :NH] if sg < 0 else G[wi, NH - 1:]
    keep = (np.abs(sec[:, 1]) > 0.6 * np.abs(sec[:, 1]).max()) & (sec[:, 2] < 0.95)
    zs, ys = sec[keep, 2], np.abs(sec[keep, 1])
    o = np.argsort(zs)
    zs, ys = zs[o], ys[o]
    an = np.linspace(-0.18, math.pi + 0.18, 33)
    q = []
    for a0, a1 in zip(an[:-1], an[1:]):
        pts = []
        for a, rr, dy in ((a0, ra - 0.034, 0.004), (a1, ra - 0.034, 0.004), (a1, ra + 0.036, 0.009), (a0, ra + 0.036, 0.009)):
            x, z = wx + rr * math.cos(a), r + rr * math.sin(a)
            y = float(np.interp(z, zs, ys)) + dy
            pts.append((x, sg * y, z))
        q.append(pts[::-1] if sg < 0 else pts)
    add("paint", q, lambda P: solid_uv("paint"), smooth=True)


def _wheel(add, wx, yo, sg, w):
    """tyre (tread, bulging sidewalls), rim (lip, spokes with depth, hub, lug nuts), brake disc and caliper"""
    r, tw, rim = w["r"], w["tw"], w["rim"]
    n = 28
    an = np.linspace(0, 2 * math.pi, n + 1)[:-1]
    P = lambda a, y, rr: (wx + rr * math.cos(a), y, r + rr * math.sin(a))          # noqa: E731
    prof = [(rim + 0.01, 0.0), (r - 0.035, -0.012), (r - 0.008, 0.012), (r, 0.03), (r, tw - 0.03), (r - 0.008, tw - 0.012),
            (r - 0.035, tw + 0.012), (rim + 0.01, tw)]
    q = []
    for k in range(n):
        a0, a1 = an[k], an[(k + 1) % n]
        for (r0, t0), (r1, t1) in zip(prof[:-1], prof[1:]):
            y0, y1 = yo - sg * t0, yo - sg * t1
            quad = [P(a0, y0, r0), P(a1, y0, r0), P(a1, y1, r1), P(a0, y1, r1)]
            q.append(quad if sg > 0 else quad[::-1])
    add("tyre", q, lambda Q: solid_uv("tyre"))
    q, qd = [], []
    yl = yo - sg * 0.004
    for k in range(n):
        a0, a1 = an[k], an[(k + 1) % n]
        quad = [P(a0, yl, rim + 0.012), P(a1, yl, rim + 0.012), P(a1, yl + sg * 0.006, rim - 0.006), P(a0, yl + sg * 0.006, rim - 0.006)]
        q.append(quad[::-1] if sg > 0 else quad)
        quad = [P(a0, yl, rim - 0.006), P(a1, yl, rim - 0.006), P(a1, yl - sg * 0.16, rim - 0.01), P(a0, yl - sg * 0.16, rim - 0.01)]
        qd += [quad, quad[::-1]]
        t = [(wx, yl - sg * 0.16, r), P(a1, yl - sg * 0.16, rim - 0.01), P(a0, yl - sg * 0.16, rim - 0.01)]
        qd += [t, t[::-1]]
    add("rim", q, lambda Q: solid_uv("rim"))
    add("dark", qd, lambda Q: solid_uv("rim_dark"))
    ns, style = w["spokes"], w["style"]
    yh = yl - sg * 0.045
    sp = []
    for k in range(ns):
        base = 2 * math.pi * k / ns
        if style in ("twin", "split"):
            sp += [(base - 0.09, 0.07), (base + 0.09, 0.07)]
        elif style == "thin":
            sp.append((base, 0.06))
        else:
            sp.append((base, 0.16))
    rh = rim * 0.30
    q = []
    for a, wdt in sp:
        wo = wdt * (0.9 if style == "star" else 1.0)
        wi_ = wdt * (0.55 if style == "star" else 1.6)
        po = [P(a - wo / 2, yl, rim - 0.01), P(a + wo / 2, yl, rim - 0.01)]
        pi = [P(a - wi_ / 2, yh, rh), P(a + wi_ / 2, yh, rh)]
        face = [pi[0], pi[1], po[1], po[0]]
        q.append(face[::-1] if sg > 0 else face)
        for e0, e1 in ((pi[0], po[0]), (po[1], pi[1])):
            b0 = (e0[0], e0[1] - sg * 0.02, e0[2])
            b1 = (e1[0], e1[1] - sg * 0.02, e1[2])
            sd = [e0, e1, b1, b0]
            q += [sd, sd[::-1]]
    hub = [P(a, yh, rh) for a in an]
    for k in range(n):
        t = [(wx, yh + sg * 0.008, r), hub[(k + 1) % n], hub[k]]
        q.append(t[::-1] if sg > 0 else t)
    add("rim", q, lambda Q: solid_uv("rim"))
    for k in range(5):
        a = 2 * math.pi * k / 5 + 0.3
        _cyl(add, "chrome", P(a, yh, rh * 0.55), (0, sg, 0), 0.011, 0.014, solid_uv("chrome"), n=6)
    _cyl(add, "chrome", (wx, yh, r), (0, sg, 0), rh * 0.32, 0.012, solid_uv("chrome"), n=12)
    yd = yl - sg * 0.10
    q = []
    for k in range(n):
        a0, a1 = an[k], an[(k + 1) % n]
        t = [(wx, yd, r), P(a0, yd, rim * 0.88), P(a1, yd, rim * 0.88)]
        q += [t, t[::-1]]
    add("disc", q, lambda Q: solid_uv("disc"))
    _box(add, "caliper", (wx - rim * 0.55, yd + sg * 0.025, r + rim * 0.45), (0.10, 0.05, 0.12), solid_uv("caliper"))


def _surface_at(G, D, y, z, front=True):
    """x of the body surface at (y, z) seen from the front (or the rear)"""
    rng = range(len(D)) if front else range(len(D) - 1, -1, -1)
    for i in rng:
        right = G[i, :NH] if y < 0 else G[i, NH - 1:][::-1]
        ys, zs = np.abs(right[:, 1]), right[:, 2]
        if zs.min() <= z <= zs.max():
            k = np.argsort(zs)
            if float(np.interp(z, zs[k], ys[k])) >= abs(y):
                return float(G[i, 0, 0])
    return None


def _plates(add, m, G, D):
    """number plates 520 x 110 mm, front and rear, 6 mm proud of the surface"""
    for rear, zp in ((False, m["front"]["plate"]), (True, m["rear"]["plate"])):
        xs = [_surface_at(G, D, yy, zp + 0.055, front=not rear) for yy in (-0.26, 0.0, 0.26)]
        if any(x is None for x in xs):
            continue
        x = (max(xs) + 0.006) if not rear else (min(xs) - 0.006)
        q = [(x, -0.26, zp), (x, 0.26, zp), (x, 0.26, zp + 0.11), (x, -0.26, zp + 0.11)]
        if rear:
            q = [q[1], q[0], q[3], q[2]]

        def uvf(P, rear=rear, zp=zp):
            u = (P[1] + 0.26) / 0.52 if not rear else (0.26 - P[1]) / 0.52
            v = (P[2] - zp) / 0.11
            return _uv(R_SOL[0] + 1024 + u * 511, R_SOL[1] + 9 + (1 - v) * 109)
        add("plate", [q], uvf)


def _mirrors(add, m, G, D):
    """door mirrors at the window's front corner: a rounded housing reaching 24 cm out, the glass towards the driver,
    an indicator along its outer front edge, a black foot on the door"""
    L = m["L"]
    d0, z0 = m["dlo"][0]
    i = int(np.argmin(np.abs(D - (d0 + 0.10))))
    sec = G[i]
    near = (sec[:, 2] > z0 - 0.06) & (sec[:, 2] < z0 + 0.06)
    yb = float(np.max(np.abs(sec[near, 1]))) if near.any() else m["Wmax"] - 0.05
    n = 16
    an = np.linspace(0, 2 * math.pi, n + 1)[:-1]
    for sg in (-1, 1):
        cx, cz = L / 2 - d0 - 0.13, z0 + 0.085
        rings = []
        for t, sc in ((0.02, 0.55), (0.06, 0.92), (0.12, 1.0), (0.18, 0.97), (0.22, 0.80), (0.245, 0.45)):
            y = sg * (yb + t)
            rings.append([(cx + math.cos(a) * 0.062 * sc + (0.012 if math.cos(a) > 0 else 0), y, cz + math.sin(a) * 0.078 * sc) for a in an])
        q = []
        for r0, r1 in zip(rings[:-1], rings[1:]):
            for k in range(n):
                quad = [r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k]]
                q.append(quad if sg > 0 else quad[::-1])
        tip = rings[-1]
        cap = [(cx, sg * (yb + 0.25), cz)]
        for k in range(n):
            t = [cap[0], tip[k], tip[(k + 1) % n]]
            q.append(t[::-1] if sg > 0 else t)
        add("paint", q, lambda P: solid_uv("paint"), smooth=True)
        gx = cx - 0.064
        gl = [(gx, sg * (yb + 0.05), cz - 0.055), (gx, sg * (yb + 0.21), cz - 0.050), (gx, sg * (yb + 0.21), cz + 0.055),
              (gx, sg * (yb + 0.05), cz + 0.06)]
        add("glass", [gl, gl[::-1]], lambda P: solid_uv("glass"))
        _box(add, "black", (cx + 0.01, sg * (yb + 0.02), cz - 0.05), (0.11, 0.05, 0.05), solid_uv("black"))
        ind = [(cx + 0.072, sg * (yb + 0.12), cz - 0.03), (cx + 0.072, sg * (yb + 0.235), cz - 0.025),
               (cx + 0.06, sg * (yb + 0.235), cz - 0.005), (cx + 0.06, sg * (yb + 0.12), cz - 0.012)]
        add("amber", [ind, ind[::-1]], lambda P: solid_uv("amber"))


def _exhausts(add, m):
    L = m["L"]
    for (y, z, rr) in m["rear"].get("exhaust", ()):
        for sg in ((-1, 1) if m["rear"].get("exhaust_twin") else (-1,)):
            _cyl(add, "chrome", (-L / 2 + 0.16, sg * y, z), (-1, 0, 0), rr, 0.14, solid_uv("chrome"), n=16, cap=True,
                 cap_part="black")


def _rails(add, m, G, D):
    ws1 = m["windshield"][1]
    d0, d1 = ws1 + 0.20, m["rearwin"][0] - 0.02
    uv = solid_uv("silver" if m["rails"] == "silver" else "black")
    for sg in (-1, 1):
        pts = []
        for dd in np.linspace(d0, d1, 12):
            i = int(np.argmin(np.abs(D - dd)))
            p = G[i, NH - 5 if sg < 0 else NH + 3].copy()
            p[2] += 0.05
            p[1] -= sg * 0.01
            pts.append(p)
        for p0, p1 in zip(pts[:-1], pts[1:]):
            ax = p1 - p0
            _cyl(add, "rail", p0, ax, 0.016, float(np.linalg.norm(ax)), uv, n=8, cap=False)
        for p in (pts[0], pts[len(pts) // 2], pts[-1]):
            _box(add, "rail", p - np.array([0, 0, 0.03]), (0.09, 0.035, 0.06), uv)



# ------------------------------------------------------------------ 3-D details
def _edge_dist(poly, x, y):
    P = np.asarray(poly, float)
    best = 1e9
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        ab = b - a
        t = float(np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / max(float(ab @ ab), 1e-12), 0, 1))
        best = min(best, math.hypot(a[0] + ab[0] * t - x, a[1] + ab[1] * t - y))
    return best


def _recess_windows(m, G, D):
    """the side windows sit 1.8 cm in from their frames, the windscreen and the rear window 1.2 cm: the frames get
    their depth (the glass drawing stays where it is: its coordinates come from the side / top views)"""
    dlo = m["dlo"]
    ws0, ws1 = m["windshield"]
    rw0, rw1 = m["rearwin"]
    for i, d in enumerate(D):
        wt = float(_f(m["Wtop"], d))
        for j in range(G.shape[1]):
            hh = j if j < NH else 2 * NH - 2 - j
            y, z = G[i, j, 1], G[i, j, 2]
            if GH0 < hh < GH1:
                if _inside(dlo, d, z) and _edge_dist(dlo, d, z) > 0.022 and \
                        not any(pa - 0.01 < d < pb + 0.01 for pa, pb in m["pillars"]):
                    G[i, j, 1] = math.copysign(max(abs(y) - 0.018, 0.05), y)
            elif hh > GH1:
                if (ws0 + 0.05 < d < ws1 - 0.04 or rw0 + 0.04 < d < rw1 - 0.04) and abs(y) < wt - 0.10:
                    G[i, j, 2] -= 0.012


def _side_y(G, D, d, z):
    """half width of the body side at (d, z) (between the sill and the belt)"""
    i = int(np.argmin(np.abs(D - d)))
    sec = G[i, :GH0 + 1]
    zs, ys = sec[:, 2], np.abs(sec[:, 1])
    o = np.argsort(zs)
    return float(np.interp(z, zs[o], ys[o]))


def _seg_y(poly, z):
    """horizontal extent of a polygon (y, z) at height z"""
    P = np.asarray(poly, float)
    xs = []
    for i in range(len(P)):
        (y0, z0), (y1, z1) = P[i], P[(i + 1) % len(P)]
        if (z0 - z) * (z1 - z) <= 0 and z0 != z1:
            xs.append(y0 + (z - z0) * (y1 - y0) / (z1 - z0))
    return (min(xs), max(xs)) if len(xs) >= 2 else None


def _seg_z(poly, y):
    P = np.asarray(poly, float)[:, ::-1]
    r = _seg_y(P, y)
    return r


def _grille3d(add, m, G, D):
    """the grille's slats / mesh and its frame as geometry: every slat end on the nose's surface (the nose leans
    back), the slats 1.4 cm inside the 2.8 cm deep opening, the frame on its edge"""
    fr = m["front"]
    g = _full(fr["grille"])
    G_ = np.array(g)
    y0, y1, z0, z1 = G_[:, 0].min(), G_[:, 0].max(), G_[:, 1].min(), G_[:, 1].max()
    style = fr["grille_style"]
    part = "chrome" if style in ("vbars", "hbars", "audi") else "black"

    def P(y, z, inset):
        x = _surface_at(G, D, y, z, front=True)
        return None if x is None else np.array([x - inset, y, z])

    def bar(p0, p1, rad, prt):
        if p0 is None or p1 is None:
            return
        Ln = float(np.linalg.norm(p1 - p0))
        if Ln > 1e-3:
            _cyl(add, prt, p0, p1 - p0, rad, Ln, solid_uv(prt), n=4, cap=False)
    if style in ("audi", "hbars"):
        for z in np.linspace(z0 + 0.02, z1 - 0.02, 8 if style == "audi" else 5):
            e = _seg_y(g, z)
            if e:
                bar(P(e[0] + 0.012, z, 0.014), P(e[1] - 0.012, z, 0.014), 0.0065, part)
        if style == "audi":
            for y in np.linspace(y0 + 0.05, y1 - 0.05, 6):
                e = _seg_z(g, y)
                if e:
                    bar(P(y, e[0] + 0.015, 0.02), P(y, e[1] - 0.015, 0.02), 0.004, "black")
    elif style == "vbars":
        for y in np.linspace(y0 + 0.025, y1 - 0.025, 17):
            e = _seg_z(g, y)
            if e:
                bar(P(y, e[0] + 0.012, 0.014), P(y, e[1] - 0.012, 0.014), 0.0065, part)
    else:
        for z in np.linspace(z0 + 0.015, z1 - 0.015, 7):
            e = _seg_y(g, z)
            if e:
                bar(P(e[0] + 0.01, z, 0.016), P(e[1] - 0.01, z, 0.016), 0.003, part)
        for y in np.linspace(y0 + 0.02, y1 - 0.02, 14):
            e = _seg_z(g, y)
            if e:
                bar(P(y, e[0] + 0.01, 0.016), P(y, e[1] - 0.01, 0.016), 0.003, part)
    pts = []
    for (ya, za), (yb, zb) in zip(g, g[1:] + g[:1]):
        k = max(1, int(math.hypot(yb - ya, zb - za) / 0.04))
        for t in np.arange(k) / k:
            pts.append(P(ya + (yb - ya) * t, za + (zb - za) * t, 0.002))
    pts = [q for q in pts if q is not None]
    for a_, b_ in zip(pts, pts[1:] + pts[:1]):
        if float(np.linalg.norm(b_ - a_)) < 0.15:
            bar(a_, b_, 0.011, "chrome")


def _strip(add, part, pts, sg, h, out=0.004):
    """a narrow strip (chrome / rubber) along points on the body side, h m tall, standing `out` off the surface"""
    q = []
    for p0, p1 in zip(pts[:-1], pts[1:]):
        a = (p0[0], p0[1] + sg * out, p0[2])
        b = (p1[0], p1[1] + sg * out, p1[2])
        quad = [a, b, (b[0], b[1], b[2] + h), (a[0], a[1], a[2] + h)]
        q.append(quad[::-1] if sg < 0 else quad)
    add(part, q, lambda P: solid_uv(part))


def _trims(add, m, G, D):
    """the belt line's strip under the side windows and, on the chrome-trimmed cars, the window frames' top"""
    L = m["L"]
    dlo = np.array(m["dlo"])
    d_a, d_b = float(dlo[:, 0].min()), float(dlo[:, 0].max())
    part = "chrome" if m["trim"] == "chrome" else "black"
    for sg in (-1, 1):
        jb = GH0 if sg < 0 else 2 * NH - 2 - GH0
        jt = GH1 if sg < 0 else 2 * NH - 2 - GH1
        belt, top = [], []
        for i, d in enumerate(D):
            if d_a + 0.02 <= d <= d_b - 0.02:
                belt.append(G[i, jb].copy())
                if part == "chrome" and _inside(m["dlo"], d, G[i, jt, 2] - 0.03):
                    top.append(G[i, jt].copy())
        if len(belt) > 1:
            _strip(add, part, belt, sg, 0.016)
        if len(top) > 1:
            _strip(add, part, top, sg, 0.012)


def _handles3d(add, m, G, D):
    L = m["L"]
    part = "chrome" if m["trim"] == "chrome" else "paint"
    for (d, z) in m["handles"]:
        for sg in (-1, 1):
            y = _side_y(G, D, d, z)
            _box(add, part, (L / 2 - d, sg * (y + 0.012), z - 0.016), (0.20, 0.022, 0.032), solid_uv(part))
            _box(add, "black", (L / 2 - d, sg * (y + 0.002), z - 0.016), (0.16, 0.012, 0.022), solid_uv("black"))


def _wipers(add, m):
    L = m["L"]
    ws0 = m["windshield"][0]
    for (d0, y0), (d1, y1) in (((ws0 + 0.03, -0.62), (ws0 + 0.11, 0.02)), ((ws0 + 0.03, 0.05), (ws0 + 0.10, 0.62))):
        pts = []
        for t in np.linspace(0, 1, 5):
            d, y = d0 + (d1 - d0) * t, y0 + (y1 - y0) * t
            z = float(_f(m["top"], d)) - 0.03 * (y / 0.6) ** 2 + 0.008
            pts.append(np.array([L / 2 - d, y, z]))
        for a, b in zip(pts[:-1], pts[1:]):
            _cyl(add, "black", a, b - a, 0.007, float(np.linalg.norm(b - a)), solid_uv("black"), n=5, cap=False)
        a = pts[0]
        _cyl(add, "black", a - np.array([0.05, 0, 0.02]), np.array([0.05, 0, 0.02]), 0.012, 0.055, solid_uv("black"), n=6)


def _antenna(add, m):
    L = m["L"]
    rw0 = m["rearwin"][0]
    d = rw0 - 0.22
    z = float(_f(m["top"], d))
    if m["key"] == "octavia":
        base = np.array([L / 2 - d, 0.0, z])
        _cyl(add, "black", base, np.array([-0.45, 0.0, 0.89]), 0.004, 0.42, solid_uv("black"), n=5)
        _cyl(add, "black", base, np.array([0, 0, 1.0]), 0.014, 0.03, solid_uv("black"), n=8)
    elif m["key"] in ("a6", "superb"):
        _box(add, "black", (L / 2 - d, 0.0, z + 0.025), (0.16, 0.05, 0.05), solid_uv("black"))
        _box(add, "black", (L / 2 - d + 0.04, 0.0, z + 0.055), (0.07, 0.035, 0.02), solid_uv("black"))


def _bezels(add, m, G, D):
    """a black rim round the lamps on the body (front head lamps, rear lamps): their outlines read sharply"""
    L = m["L"]
    sets = [(m["front"]["head"], True)]
    if not m["rear"].get("tail_band"):
        sets.append((m["rear"]["tail"], False))
    for poly, front in sets:
        for sg in (-1, 1):
            pts = []
            P2 = list(poly)
            for (ya, za), (yb, zb) in zip(P2, P2[1:] + P2[:1]):          # every 3 cm along the outline, on the surface
                k = max(1, int(math.hypot(yb - ya, zb - za) / 0.03))
                for t in np.arange(k) / k:
                    y, z = ya + (yb - ya) * t, za + (zb - za) * t
                    x = _surface_at(G, D, sg * y, z, front=front)
                    if x is not None:
                        pts.append(np.array([x + (0.004 if front else -0.004), sg * y, z]))
            if len(pts) < 3:
                continue
            for a, b in zip(pts, pts[1:] + pts[:1]):
                Ln = float(np.linalg.norm(b - a))
                if 1e-3 < Ln < 0.12:
                    _cyl(add, "black", a, b - a, 0.005, Ln, solid_uv("black"), n=4, cap=False)


def _spoiler(add, m):
    """estates: the roof spoiler over the tailgate's window"""
    if not m.get("estate"):
        return
    L = m["L"]
    rw0 = m["rearwin"][0]
    z = float(_f(m["top"], rw0 - 0.05))
    w = float(_f(m["Wtop"], rw0)) - 0.03
    w = w - 0.03
    _box(add, "paint", (L / 2 - rw0 + 0.03, 0.0, z - 0.012), (0.12, 2 * w, 0.028), solid_uv("paint"))
    _box(add, "black", (L / 2 - rw0 - 0.035, 0.0, z - 0.022), (0.012, 2 * w - 0.08, 0.022), solid_uv("black"))


def _repeaters(add, m, G, D):
    """side indicators on the front wings (the Lexuses; the others have them in the mirrors)"""
    if m["key"] not in ("gs300", "is200"):
        return
    L = m["L"]
    d = m["wheels"]["df"] + 0.42
    z = float(_f(m["shoulder"], d)) - 0.06
    for sg in (-1, 1):
        y = _side_y(G, D, d, z)
        _box(add, "amber", (L / 2 - d, sg * (y + 0.003), z), (0.07, 0.008, 0.028), solid_uv("amber"))


def place(B, key, p, yaw, group="phys"):
    """a parked car: body etc. (visual), a box inside it (collision)"""
    parts = mesh(key)
    ct, st = math.cos(yaw), math.sin(yaw)
    zg = B.ground(float(p[0]), float(p[1]))
    if getattr(B, "S", None) is not None and B.S.get("net") is not None:
        import roadnet as NET
        q_ = np.array([[float(p[0]), float(p[1])]])
        if NET.field_at(B.S, q_)[0] < 0.0:
            zg = float(NET.height(B, B.S, q_)[0])

    def world(W_):
        return np.c_[p[0] + W_[:, 0] * ct - W_[:, 1] * st, p[1] + W_[:, 0] * st + W_[:, 1] * ct, zg + W_[:, 2]]
    mat = "det_car_" + key
    for part, (V, F, UV) in parts.items():
        B.g.add(mat, world(V), F, UV, "vis")
    m = MODELS[key]
    x, y = m["L"] / 2 - .25, m["Wmax"] - .12
    Q = np.array([(sx * x, sy * y, z) for z in (.30, 1.05) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], float)
    bf = [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7), (4, 5, 6), (4, 6, 7)]
    B.g.add(mat, world(Q), np.array(bf, np.int64), np.tile(np.array([solid_uv("black")]), (8, 1)), group)


# ------------------------------------------------------------------ textures
def make_textures(tex_dir):
    import os
    for key in MODELS:
        _texture(key).save(os.path.join(tex_dir, "det_car_%s_diff.png" % key))


def _texture(key):
    from PIL import Image, ImageDraw
    m = MODELS[key]
    paint = m["paint"]
    im = Image.new("RGB", (T, T), paint)
    d = ImageDraw.Draw(im)
    lum = sum(paint) / 3
    gap = tuple(int(c * 0.35) for c in paint) if lum > 60 else (4, 4, 6)
    shade = tuple(int(c * 0.82) for c in paint) if lum > 60 else tuple(min(255, int(c * 1.6 + 10)) for c in paint)
    cols = dict(paint=paint, black=(16, 16, 18), chrome=(210, 213, 218), silver=(180, 182, 186), tyre=(24, 24, 26),
                rim=(196, 198, 202), rim_dark=(40, 40, 44), disc=(120, 118, 114), caliper=(60, 62, 66),
                glass=(30, 36, 44), lens=(220, 226, 232), red=(170, 14, 18), amber=(235, 140, 20), plastic=(34, 34, 37),
                plate=(245, 245, 245), interior=(36, 36, 40))
    for k, name in enumerate(SOLIDS):
        d.rectangle((R_SOL[0] + 64 * k, R_SOL[1], R_SOL[0] + 64 * k + 63, R_SOL[1] + 127), fill=cols[name])
    _plate_tex(im, (R_SOL[0] + 1024, R_SOL[1] + 9))
    _draw_side(_ViewDraw(d, lambda dd, z: side_px(m, dd, z)), m, cols, gap, shade)
    _draw_top(_ViewDraw(d, lambda dd, y: top_px(m, dd, y)), m, cols, gap, shade)
    _draw_front(_ViewDraw(d, lambda y, z: end_px(False, y, z)), m, cols, gap)
    _draw_rear(_ViewDraw(d, lambda y, z: end_px(True, y, z)), m, cols, gap)
    return im


class _ViewDraw:
    def __init__(self, d, f):
        self.d, self.f = d, f

    def poly(self, pts, fill=None, outline=None, width=1):
        P = [self.f(*p) for p in pts]
        if fill is not None:
            self.d.polygon(P, fill=fill)
        if outline is not None:
            self.d.line(P + [P[0]], fill=outline, width=width, joint="curve")

    def line(self, pts, fill, width=2):
        self.d.line([self.f(*p) for p in pts], fill=fill, width=width, joint="curve")

    def ell(self, a, b, ra, rb, fill=None, outline=None, width=1):
        p0, p1 = self.f(a - ra, b - rb), self.f(a + ra, b + rb)
        box = (min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1]))
        self.d.ellipse(box, fill=fill, outline=outline, width=width)

    def grad_poly(self, pts, c0, c1):
        """a polygon filled with a vertical gradient (c0 at its bottom, c1 at its top)"""
        from PIL import Image, ImageDraw
        P = np.array([self.f(*p) for p in pts])
        x0, y_top, y_bot = P[:, 0].min(), P[:, 1].min(), P[:, 1].max()
        w, h = int(P[:, 0].max() - x0) + 3, int(y_bot - y_top) + 3
        if w < 2 or h < 2:
            return
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).polygon([(x - x0 + 1, y - y_top + 1) for x, y in P], fill=255)
        grad = Image.new("RGB", (w, h))
        gd = ImageDraw.Draw(grad)
        for yy in range(h):
            t = yy / max(h - 1, 1)
            gd.line((0, yy, w, yy), fill=tuple(int(c1[k] * (1 - t) + c0[k] * t) for k in range(3)))
        self.d._image.paste(grad, (int(x0) - 1, int(y_top) - 1), mask)


def _mir(pts):
    return [(-y, z) for (y, z) in pts]


def _draw_side(S, m, cols, gap, shade):
    """the side, front of the car to the left of the picture (d grows to the right)"""
    L = m["L"]
    ds = np.linspace(0.3, L - 0.2, 60)
    if m.get("crease_line", True):
        S.line([(dd, float(_f(m["shoulder"], dd)) - 0.012) for dd in ds], shade, 3)
    if m.get("side_strip"):
        z0, z1 = m["side_strip"]
        S.poly([(0.25, z0), (L - 0.2, z0), (L - 0.2, z1), (0.25, z1)], fill=(40, 40, 44))
    d0, d1, zs = m["sill"]
    S.poly([(d0, zs - 0.06), (d1, zs - 0.06), (d1, zs + 0.012), (d0, zs + 0.012)], fill=shade)
    S.line([(d0, zs + 0.012), (d1, zs + 0.012)], gap, 2)
    # windows: the frame, the glass with a sky reflection, the seats behind it, pillars, a light streak
    dlo = m["dlo"]
    S.poly(dlo, fill=(10, 10, 12), outline=(10, 10, 12), width=10)
    S.grad_poly(dlo, (26, 30, 36), (96, 112, 128))
    zb = min(z for _, z in dlo)
    for dd in (m["pillars"][0][0] - 0.45, m["pillars"][0][1] + 0.55):
        S.poly([(dd - 0.12, zb + 0.02), (dd + 0.08, zb + 0.02), (dd + 0.05, zb + 0.22), (dd - 0.10, zb + 0.24)], fill=(22, 22, 26))
        S.ell(dd - 0.03, zb + 0.30, 0.07, 0.06, fill=(22, 22, 26))
    for (pa, pb) in m["pillars"]:
        S.poly([(pa, zb - 0.01), (pb, zb - 0.01), (pb, 1.6), (pa, 1.6)], fill=(10, 10, 12))
    dA = dlo[0][0]
    S.line([(dA + 0.3, zb + 0.05), (dA + 0.8, zb + 0.32)], (120, 134, 150), 6)
    S.line(dlo + [dlo[0]], cols["chrome"] if m["trim"] == "chrome" else (14, 14, 16), 4)
    for g in m["gaps"]:
        S.line(g, gap, 3)
    for (dd, z) in m["handles"]:
        S.poly([(dd - 0.10, z - 0.018), (dd + 0.10, z - 0.018), (dd + 0.10, z + 0.018), (dd - 0.10, z + 0.018)],
               fill=cols["chrome"] if m["trim"] == "chrome" else shade, outline=gap, width=2)
        S.line([(dd - 0.09, z - 0.026), (dd + 0.09, z - 0.026)], gap, 2)
    sl = m["side_lamps"]
    S.poly(sl["head"], fill=cols["lens"], outline=(30, 30, 34), width=3)
    hd = np.array(sl["head"])
    S.ell(float(hd[:, 0].mean()), float(hd[:, 1].mean()), 0.05, 0.02, fill=(150, 160, 170))
    S.poly(sl["tail"], fill=cols["red"], outline=(30, 10, 10), width=3)
    S.poly(sl["fog"], fill=(24, 24, 26))
    S.ell(L - 1.0, float(_f(m["shoulder"], L - 1.0)) - 0.02, 0.085, 0.085, outline=gap, width=2)
    w = m["wheels"]
    for dc in (w["df"], w["df"] + w["wb"]):
        S.ell(dc, w["r"], w["r"] + 0.075, w["r"] + 0.075, outline=shade, width=6)
    S.line([(0.02, m["front"]["lip"] + 0.08), (0.35, m["front"]["lip"] + 0.07)], gap, 2)
    S.line([(L - 0.4, m["rear"]["bumper"][1]), (L, m["rear"]["bumper"][1])], gap, 2)


def _draw_top(Tp, m, cols, gap, shade):
    """from above: d to the right, y up = the car's left"""
    L = m["L"]
    ws0, ws1 = m["windshield"]
    rw0, rw1 = m["rearwin"]

    def band(d0, d1, inset):
        pts = [(dd, float(_f(m["Wtop"], dd)) - inset) for dd in np.linspace(d0, d1, 12)]
        return pts + [(dd, -float(_f(m["Wtop"], dd)) + inset) for dd in np.linspace(d1, d0, 12)]
    Tp.poly(band(ws0, ws1, 0.075), fill=(10, 10, 12), outline=(10, 10, 12), width=8)
    Tp.poly(band(ws0 + 0.02, ws1 - 0.02, 0.09), fill=(40, 48, 58))
    Tp.poly([(ws0 + 0.06, -0.62), (ws0 + 0.30, -0.58), (ws0 + 0.30, 0.58), (ws0 + 0.06, 0.62)], fill=(20, 22, 26))
    Tp.poly([(ws1 - 0.16, -0.10), (ws1 - 0.08, -0.10), (ws1 - 0.08, 0.10), (ws1 - 0.16, 0.10)], fill=(16, 16, 18))
    Tp.line([(ws0 + 0.03, -0.62), (ws0 + 0.10, 0.02)], (8, 8, 8), 5)
    Tp.line([(ws0 + 0.03, 0.05), (ws0 + 0.09, 0.62)], (8, 8, 8), 5)
    Tp.poly(band(rw0, rw1, 0.08), fill=(10, 10, 12), outline=(10, 10, 12), width=8)
    Tp.poly(band(rw0 + 0.02, rw1 - 0.02, 0.095), fill=(40, 48, 58))
    if m.get("estate"):
        Tp.line([(rw1 - 0.06, -0.02), (rw0 + 0.12, 0.30)], (8, 8, 8), 4)
    else:
        Tp.line([(rw1 + 0.03, -0.70), (rw1 + 0.03, 0.70)], gap, 3)
        Tp.line([(L - 0.12, -0.70), (L - 0.12, 0.70)], gap, 2)
    fr = m["front"]
    g = np.array(fr["grille"])
    hd = np.array(fr["head"])
    zg_top = float(g[:, 1].max())
    d_g = 0.02
    for dd in np.arange(0.0, 0.6, 0.005):                     # where the nose reaches the top of the grille
        if float(_f(m["top"], dd)) >= zg_top + 0.01:
            d_g = dd
            break
    y_h = float(hd[:, 0].max())
    d_h = d_g
    for dd in np.arange(d_g, 0.9, 0.005):                     # ... and the top of the lamps at their outer end
        if float(_f(m["top"], dd)) >= float(hd[:, 1].max()) + 0.02 and _plan(m, dd) > y_h:
            d_h = dd
            break
    for sg in (-1, 1):
        Tp.line([(d_g, 0.0), (d_g + 0.03, sg * float(g[:, 0].max())), (d_h, sg * (y_h - 0.05)),
                 (d_h + 0.15, sg * (_plan(m, d_h + 0.15) - 0.06)), (ws0 - 0.03, sg * (float(_f(m["Wtop"], ws0)) - 0.02))], gap, 3)
        Tp.line([(d_g + 0.25, sg * 0.28), (ws0 - 0.08, sg * 0.42)], shade, 3)
    for sg in (-1, 1):
        fp = _footprint(m, [(sg * y, z) for (y, z) in fr["head"]], front=True)
        if fp:
            Tp.grad_poly(fp, (150, 158, 168), (225, 232, 240))
            Tp.poly(fp, outline=(20, 20, 22), width=3)
        fp = _footprint(m, [(sg * y, z) for (y, z) in m["rear"]["tail"] if y > 0.05] or [(0, 0)], front=False)
        if fp and len(fp) > 2:
            Tp.poly(fp, fill=cols["red"], outline=(20, 8, 8), width=3)


def _footprint(m, poly_yz, front=True):
    """where an outline seen from the front (or the rear) lies on the body, in plan (d, y) - no further back than
    the lamp reaches in the side view"""
    L = m["L"]
    sl = np.array(m["side_lamps"]["head" if front else "tail"])
    dmax = float(sl[:, 0].max()) if front else float(sl[:, 0].min())
    out = []
    for (y, z) in poly_yz:
        rng = np.arange(0.0, 0.9, 0.005) if front else np.arange(L, L - 0.9, -0.005)
        for d in rng:
            sec = _section(m, d)
            ys = np.array([p[0] for p in sec])
            zs = np.array([p[1] for p in sec])
            k = np.argsort(zs)
            if zs.min() <= z <= zs.max() and float(np.interp(z, zs[k], ys[k])) >= abs(y):
                out.append((float(min(d, dmax)) if front else float(max(d, dmax)), float(y)))
                break
        else:
            out.append((dmax, float(y)))
    return out


def _draw_front(F, m, cols, gap):
    fr = m["front"]
    chrome, black = cols["chrome"], (14, 14, 16)
    F.poly(_full([(0.0, 0.0), (0.95, 0.0), (0.95, fr["lip"]), (0.0, fr["lip"])]), fill=(20, 20, 22))
    g = _full(fr["grille"])
    F.poly(g, fill=(12, 12, 14))
    G = np.array(g)
    y0, y1, z0, z1 = G[:, 0].min(), G[:, 0].max(), G[:, 1].min(), G[:, 1].max()
    gs = fr["grille_style"]
    if gs == "audi":
        for z in np.linspace(z0 + 0.03, z1 - 0.03, 8):
            F.line([(y0 + 0.02, z), (y1 - 0.02, z)], (110, 112, 118), 4)
        for y in np.linspace(y0 + 0.04, y1 - 0.04, 7):
            F.line([(y, z0 + 0.02), (y, z1 - 0.02)], (70, 72, 76), 3)
    elif gs == "vbars":
        for y in np.linspace(y0 + 0.03, y1 - 0.03, 18):
            F.line([(y, z0 + 0.015), (y, z1 - 0.015)], chrome, 5)
    elif gs == "hbars":
        for z in np.linspace(z0 + 0.012, z1 - 0.012, 6):
            F.line([(y0 + 0.01, z), (y1 - 0.01, z)], chrome, 4)
    else:
        for k, zz in enumerate(np.arange(z0 + 0.01, z1, 0.022)):
            for yy in np.arange(y0 + 0.01, y1, 0.03):
                yy2 = yy + (0.015 if k % 2 else 0.0)
                if _inside(g, yy2, zz):
                    F.ell(yy2, zz, 0.010, 0.007, fill=(36, 36, 40))
    F.poly(g, outline=chrome, width=7)
    for p in fr.get("intakes", ()):
        shapes = [_full(p)] if p[0][0] == 0 else [p, _mir(p)]
        for pp in shapes:
            F.poly(pp, fill=(10, 10, 12), outline=(40, 40, 44), width=3)
            P = np.array(pp)
            for z in np.linspace(P[:, 1].min() + 0.02, P[:, 1].max() - 0.02, 3):
                F.line([(P[:, 0].min() + 0.02, z), (P[:, 0].max() - 0.02, z)], (34, 34, 38), 3)
    for (y, z, rr) in fr.get("fogs", ()):
        for sg in (-1, 1):
            F.ell(sg * y, z, rr, rr * 0.8, fill=(200, 206, 212), outline=chrome, width=3)
            F.ell(sg * y, z, rr * 0.45, rr * 0.36, fill=(240, 240, 236))
    if fr.get("rub_strip"):
        z0_, z1_ = fr["rub_strip"]
        F.poly(_full([(0.0, z0_), (0.92, z0_), (0.92, z1_), (0.0, z1_)]), fill=(40, 40, 44))
    for sg in (-1, 1):
        hp = [(sg * y, z) for (y, z) in fr["head"]]
        F.grad_poly(hp, (120, 126, 134), (230, 236, 242))
        for (y, z, rr) in fr.get("head_proj", ()):
            F.ell(sg * y, z, rr * 1.25, rr * 1.15, fill=(60, 64, 70))
            F.ell(sg * y, z, rr, rr * 0.95, fill=(210, 216, 224), outline=(90, 94, 100), width=3)
            F.ell(sg * y, z, rr * 0.45, rr * 0.42, fill=(250, 250, 250))
        if fr.get("drl"):
            F.line([(sg * y, z) for (y, z) in fr["drl"]], (255, 255, 250), 6)
        if fr.get("amber"):
            (ya, za), (yb, zb) = fr["amber"]
            F.poly([(sg * ya, za), (sg * yb, za), (sg * yb, zb), (sg * ya, zb)], fill=(240, 170, 60))
        F.poly(hp, outline=(20, 20, 22), width=4)
    if fr.get("washers"):
        for sg in (-1, 1):
            F.ell(sg * 0.62, 0.575, 0.03, 0.012, fill=(30, 30, 34))
    F.line([(-0.6, 0.79), (0.6, 0.79)], gap, 2)


def _draw_rear(R, m, cols, gap):
    rr = m["rear"]
    red, chrome = cols["red"], cols["chrome"]
    zb0, zb1 = rr["bumper"]
    R.poly(_full([(0.0, zb0), (0.95, zb0), (0.95, zb1), (0.0, zb1)]), outline=gap, width=3)
    if rr.get("diffuser"):
        z0, z1 = rr["diffuser"]
        R.poly(_full([(0.0, z0), (0.80, z0), (0.76, z1), (0.0, z1)]), fill=(18, 18, 20))
    R.poly(_full([(0.0, 0.0), (0.95, 0.0), (0.95, zb0), (0.0, zb0)]), fill=(20, 20, 22))
    if rr.get("rub_strip"):
        z0_, z1_ = rr["rub_strip"]
        R.poly(_full([(0.0, z0_), (0.92, z0_), (0.92, z1_), (0.0, z1_)]), fill=(40, 40, 44))
    if rr.get("reflector"):
        (ya, za), (yb, zb) = rr["reflector"]
        for sg in (-1, 1):
            R.poly([(sg * ya, za - 0.012), (sg * yb, za - 0.012), (sg * yb, zb + 0.012), (sg * ya, zb + 0.012)], fill=(150, 10, 14))
    if rr.get("plate_recess"):
        zp = rr["plate"]
        R.poly(_full([(0.0, zp - 0.03), (0.32, zp - 0.03), (0.33, zp + 0.15), (0.0, zp + 0.15)]), outline=gap, width=3)
    if rr.get("chrome_strip"):
        z, half = rr["chrome_strip"]
        R.poly(_full([(0.0, z - 0.008), (half, z - 0.008), (half, z + 0.008), (0.0, z + 0.008)]), fill=chrome)
    tl = rr["tail"]
    if rr.get("tail_band"):
        R.poly(_full(tl), fill=red, outline=(20, 8, 8), width=4)
        Tl = np.array(_full(tl))
        for z in np.linspace(Tl[:, 1].min() + 0.02, Tl[:, 1].max() - 0.02, 4):
            R.line([(Tl[:, 0].min(), z), (Tl[:, 0].max(), z)], (120, 8, 12), 2)
        for sg in (-1, 1):
            R.poly([(sg * 0.40, 0.73), (sg * 0.55, 0.73), (sg * 0.55, 0.85), (sg * 0.40, 0.85)], fill=(230, 230, 230))
    else:
        for sg in (-1, 1):
            tp = [(sg * y, z) for (y, z) in tl]
            Tl = np.array(tp)
            ya, yb = np.abs(Tl[:, 0]).min(), np.abs(Tl[:, 0]).max()
            za, zb = Tl[:, 1].min(), Tl[:, 1].max()
            if rr.get("chrono"):
                R.poly(tp, fill=(226, 230, 236), outline=(40, 40, 44), width=4)
                for (y, z, r_) in rr["chrono"]:
                    R.ell(sg * y, z, r_, r_ * 0.9, fill=red, outline=(140, 140, 146), width=4)
                    R.ell(sg * y, z, r_ * 0.45, r_ * 0.4, fill=(240, 240, 240))
                continue
            R.poly(tp, fill=red, outline=(20, 8, 8), width=4)
            for z in np.linspace(za + 0.02, zb - 0.02, 3):
                R.line([(sg * (ya + 0.02), z), (sg * (yb - 0.02), z)], (215, 40, 44), 3)
            R.poly([(sg * (ya + 0.03), za + 0.045), (sg * (ya + 0.16), za + 0.045), (sg * (ya + 0.16), za + 0.075),
                    (sg * (ya + 0.03), za + 0.075)], fill=(236, 236, 236))
            if rr.get("tail_split"):
                R.line([(sg * rr["tail_split"], za - 0.01), (sg * rr["tail_split"], zb + 0.01)], gap, 3)
    if m.get("estate"):
        rw0, rw1 = m["rearwin"]
        ds = np.linspace(rw0, rw1, 14)
        gl = [(float(_f(m["Wtop"], dd)) - 0.075, float(_f(m["top"], dd)) - 0.03) for dd in ds]
        gl = gl + [(-y, z) for (y, z) in gl[::-1]]
        R.poly(gl, fill=(10, 10, 12), outline=(10, 10, 12), width=10)
        R.grad_poly(gl, (30, 34, 40), (90, 104, 120))
        R.line([(0.0, gl[-1][1] + 0.02), (0.32, gl[0][1] + 0.28)], (8, 8, 8), 5)          # the rear wiper
        R.line([(-0.28, gl[0][1] - 0.005), (0.28, gl[0][1] - 0.005)], (200, 10, 16), 6)     # third brake light
    R.line([(-0.72, rr["plate"] - 0.08), (0.72, rr["plate"] - 0.08)], gap, 2)


def _plate_tex(im, xy):
    """a Hungarian number plate 512 x 110 px: EU strip, H, a made-up number"""
    from PIL import ImageDraw, ImageFont
    x0, y0 = xy
    d = ImageDraw.Draw(im)
    d.rectangle((x0, y0, x0 + 511, y0 + 109), fill=(246, 246, 246), outline=(20, 20, 20), width=4)
    d.rectangle((x0 + 4, y0 + 4, x0 + 52, y0 + 105), fill=(20, 50, 160))
    try:
        f1 = ImageFont.truetype("arialbd.ttf", 26)
        f2 = ImageFont.truetype("arialbd.ttf", 74)
    except Exception:  # noqa
        f1 = f2 = ImageFont.load_default()
    d.text((x0 + 18, y0 + 68), "H", fill=(250, 250, 250), font=f1)
    d.text((x0 + 80, y0 + 14), "ABC-123", fill=(16, 16, 16), font=f2)
