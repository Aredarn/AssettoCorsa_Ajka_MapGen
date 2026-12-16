# -*- coding: utf-8 -*-
"""the fuel stations of Papa for the north ring (fuel_sites.py reads SITES from here; same form, see its docstring).
Measured on the aerial photo (papa crops of 140 m, 1300 px), colours from Street View (looking only). `shift` moves the
photo's frame onto the streets of the map: the OSM streets lie 2-5 m north-west of the photo here.
Left out: the Concordia pump (node 4176903092), a haulier's own yard behind buildings, not seen from the road.
(c) OpenStreetMap contributors, ODbL."""
import numpy as np


def _aff(a, b, c, d, e, f):
    return np.array([[a, b], [c, d], [e, f]])


SITES = {
    # the automatic pumps beside the Aldi at the MiG-21 roundabout: one island, no shop
    "papa_aldi": dict(
        region="papa", at=(-4857, 23339), brand="omv", style="omv", shift=(0.5, 1.5),
        aff=_aff(.111315, .003496, .003485, -.110971, -74.467957, 69.927629), drop=(825365616, 1015909521),
        poly=[(448, 596), (480, 545), (500, 500), (545, 468), (610, 505), (700, 552), (742, 600), (752, 632), (728, 655),
              (690, 660), (650, 700), (628, 735), (618, 790), (570, 806), (500, 800), (440, 775), (500, 752), (528, 722),
              (520, 695), (498, 672)],
        canopy=((564, 634), 14.6, 7.6, -42), rows=(0.0,), box=((722, 668), 48), pylon=((655, 800), 48)),
    # Shell between the same roundabout and the shopping centre's car park
    "papa_shell_w": dict(
        region="papa", at=(-4770, 23311), brand="shell", style="shell", shift=(-2.0, 3.0),
        aff=_aff(.111159, .003493, .003482, -.110816, -74.418933, 69.92792), drop=(229077293,),
        poly=[(575, 500), (620, 468), (680, 462), (735, 485), (800, 530), (850, 575), (862, 625), (820, 660), (745, 740),
              (700, 795), (655, 850), (625, 888), (575, 850), (500, 745), (520, 660), (505, 640), (530, 580)],
        canopy=((627, 696), 15.6, 21.0, -41), rows=(-6.2, 0.0, 6.2), shop=((541, 803), 13.0, 8.0, -41, 1),
        pylon=((772, 712), 49)),
    # the bus company's pumps on Celli ut: a plain white canopy, no brand (plain=True: no word on it)
    "papa_bus": dict(
        region="papa", at=(-4761, 23429), brand="volanbusz", style="agip_white", plain=True, shift=(-1.0, 3.5),
        aff=_aff(.111313, .003498, .003487, -.110969, -74.54988, 69.923587),
        drop=(871177165, 871177177, 871177178, 871177179, 871177181, 871177182, 1085817802),
        poly=[(505, 818), (560, 800), (590, 765), (640, 690), (700, 640), (770, 690), (820, 640), (900, 560), (960, 620),
              (880, 705), (800, 780), (735, 845), (690, 895), (640, 945), (585, 1000), (545, 1010), (520, 930), (510, 870)],
        canopy=((686, 755), 14.2, 14.4, 41), rows=(-3.4, 3.4), box=((517, 768), 41), pylon=((735, 880), 41)),
    # Shell at the Korona utca roundabout, under the water tower
    "papa_shell": dict(
        region="papa", at=(-3829, 24191), brand="shell", style="shell", shift=(-4.0, 2.0),
        aff=_aff(.111299, .003516, .003505, -.110956, -74.456605, 69.861722),
        drop=(300018972, 223587913, 806909182, 806909183),
        poly=[(520, 450), (600, 440), (690, 470), (705, 560), (705, 640), (680, 690), (590, 765), (510, 825), (490, 760),
              (492, 680), (535, 600), (530, 520)],
        ways=[([(445, 780), (540, 758), (611, 709)], 5.0, False)],               # the south entrance, off Korona utca
        canopy=((618, 630), 17.0, 14.0, 84), rows=(-3.4, 3.4), shop=((738, 590), 11.0, 7.0, 84, 1), pylon=((470, 700), 84)),
    # (the long house with the wash bays: cache_papa/papa_extra.json)
    # MOL between Budai Nagy Antal and Jokai utca
    "papa_mol": dict(
        region="papa", at=(-2618, 23450), brand="mol", style="mol", shift=(-2.5, 3.2),
        aff=_aff(.111314, .003538, .003527, -.11097, -74.504901, 69.899699),
        drop=(300019336, 973618793, 973618787, 973618794, 973618795),
        poly=[(318, 682), (395, 625), (450, 590), (490, 640), (545, 640), (590, 655), (650, 745), (620, 800), (600, 880),
              (540, 890), (480, 868), (430, 828), (385, 770), (340, 715)],
        canopy=((568, 750), 15.0, 14.6, 40), rows=(-3.6, 3.6), pylon=((335, 830), 40)),       # (its shop is the tiled house behind: cache_papa/papa_extra.json)
    # Oil! on Veszpremi ut: the long white canopy in front of the old factory
    "papa_oil": dict(
        region="papa", at=(-986, 21313), brand="oil", style="oil", shift=(-4.0, 3.0),
        aff=_aff(.111355, .003568, .003557, -.111011, -74.673097, 69.878476), drop=(973076298, 973076293),
        poly=[(560, 330), (590, 360), (690, 500), (790, 650), (750, 665), (690, 760), (640, 800), (560, 830), (490, 720),
              (400, 590), (345, 500), (420, 480), (480, 400)],
        ways=[([(581, 237), (552, 341), (394, 484), (663, 842)], 6.0, False)],   # in off Veszpremi ut, out to the side street
        canopy=((580, 562), 26.0, 13.0, -56), rows=(-3.2, 3.2), shop=((697, 674), 9.0, 12.0, -56, 0), pylon=((795, 680), 34)),
}
