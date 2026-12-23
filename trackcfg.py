"""
trackcfg.py - which map is being built. Select with the environment variable TRACK (default: bakony).
Each map has its own cache and output folder; textures, sprites and the downloaded assets are shared.

    TRACK=ajka  blender -b --python bakony_ac/build_track.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = os.environ.get("TRACK", "bakony").strip().lower() or "bakony"

LIDAR_CREDIT = (" Elevation based on LiDAR terrain data provided by Lechner Knowledge Center, resampled and "
                "modified (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/).")
CREDITS = (" Map data (c) OpenStreetMap contributors (ODbL); buildings partly from Microsoft Global ML Building "
           "Footprints (ODbL); elevation: Terrarium tiles (Mapzen / AWS open data); tree cover: Copernicus Land "
           "Monitoring Service HRL 2018 (c) European Union; land cover: ESA WorldCover 2021 (CC BY 4.0); street-level "
           "data: Mapillary contributors (CC BY-SA); textures and plants: Poly Haven and ambientCG (CC0).")

TRACKS = {
    "bakony": dict(
        out_name="bakony_loop", title="Bakony Loop", desc="Bakonykoppany - Bakonybel - Zirc - Csesznek.",
        city="Bakonybel", geotags=["47.26", "17.73"],
        places=["Bakonykoppány", "Bakonybél", "Zirc", "Csesznek"],
        via=[],
        # Bakonybel: keep the loop on road 8301 (Papai ut - Szent Gellert ter - Fo utca - Koveshegy utca)
        # Csesznek: stay on road 82, the curvy valley section below the castle, not the village road
        via_before={"Bakonybél": [(47.25763, 17.72157), (47.25286, 17.72616)],
                    "Csesznek": [(47.334952, 17.885441), (47.341537, 17.878307)]},
        via_after={"Bakonybél": [(47.2530478, 17.7316193), (47.2556125, 17.7313111), (47.2565214, 17.7324615),
                                 (47.2560066, 17.7359216)],
                   "Csesznek": [(47.351762, 17.869571), (47.353477, 17.873359), (47.356551, 17.87104),
                                (47.361489, 17.873664), (47.365362, 17.874804)]},
        road_ref_w={"82": 7.0, "832": 6.6, "8301": 6.0, "83123": 5.6, "82113": 5.0, "8219": 6.0},
        town_centres=[(47.2626, 17.8730)],                       # Zirc, Rakoczi ter (lat, lon)
        extra_osm=["zirc_osm.json", "csesznek_osm.json"],
    ),
    # merged map, Bakony region (2026-12-08, the driver: "Ajka + Bakony + the whole county, the Bakony woods done
    # like Ajka"): the Bakony loop (same route / places as "bakony", cache copied from cache/) at Ajka quality -
    # LiDAR DTM, open villages, country-road woods - plus the Harskut connector (road 8 Herend - Marko, 83111 Marko -
    # Harskut - Penzesgyor). Built round Ajka's origin, so its kn5 sits beside ajka_devecser's at POSITION=0.
    "bakony2": dict(
        out_name="bakony_region", title="Bakony (merged map region)",
        desc="Bakonykoppany - Bakonybel - Zirc - Csesznek, and the Harskut road from Herend.",
        city="Bakonybel", geotags=["47.26", "17.73"],
        places=["Bakonykoppány", "Bakonybél", "Zirc", "Csesznek"],
        via=[],
        via_before={"Bakonybél": [(47.25763, 17.72157), (47.25286, 17.72616)],
                    "Csesznek": [(47.334952, 17.885441), (47.341537, 17.878307)]},
        via_after={"Bakonybél": [(47.2530478, 17.7316193), (47.2556125, 17.7313111), (47.2565214, 17.7324615),
                                 (47.2560066, 17.7359216)],
                   "Csesznek": [(47.351762, 17.869571), (47.353477, 17.873359), (47.356551, 17.87104),
                                (47.361489, 17.873664), (47.365362, 17.874804)]},
        road_ref_w={"82": 7.0, "832": 6.6, "8301": 6.0, "83123": 5.6, "82113": 5.0, "8219": 6.0, "83111": 5.6, "83134": 5.5, "83103": 5.5},
        town_centres=[(47.2626, 17.8730)],                       # Zirc, Rakoczi ter (lat, lon)
        extra_osm=["zirc_osm.json", "csesznek_osm.json"],
        world_origin=(689700.0, 5220500.0),                      # = Ajka's (route-centred) origin, UTM 33N
        world_base=145,                                          # = Ajka v85's elevation base (m taken off Z)
        # where it meets Ajka (Herend, built by both): only east of lon 17.762 between these latitudes
        seam=dict(lon=17.762, lat_from=47.10, lat_to=47.16, keep="east"),
        # v98: this region's heights bend onto Ajka's where they meet (seam_fit.py); Ajka is built first
        fit_to=["out_ajka/ac_track/ajka_devecser_scenery.kn5"], footprint_out=True,
        dem_lidar=("../cache_ajka/lechner/Veszprem_DTM_25m_opendata_V1.tif", 23700),
        canopy_correction=False,
        width_scale=1.2,
        profile_lambda=100.0, profile_pre_sigma=20.0, street_lambda=400.0,
        # the LiDAR model shows the stream bed under the bridges: no data there (bridges/v99/bridges.py)
        profile_ignore_km=[(1.550, 1.641), (3.750, 3.845), (4.550, 4.641), (5.823, 5.928), (9.582, 9.671), (12.873, 12.962),
                           (14.076, 14.165), (17.571, 17.669), (18.358, 18.450), (20.738, 20.849), (21.551, 21.640), (21.727, 21.824),
                           (22.410, 22.504), (22.894, 22.989), (31.690, 31.785), (44.198, 44.288), (48.224, 48.318), (58.949, 59.056),
                           (60.581, 60.673), (64.335, 64.430), (65.942, 66.031), (66.349, 66.444), (67.639, 67.729), (67.977, 68.075),
                           (70.064, 70.152), (73.895, 73.991), (74.319, 74.411), (79.216, 79.316)],
        # open world: the villages on the loop whole, the Harskut connector; terrain 500 m from the loop (the county
        # tier fills in beyond it; Ajka has 1000 m - the Bakony loop is 81 km, three times Ajka's, so RAM / size)
        open_streets=True, terrain_radius=500.0,
        open_areas=["bakony_villages.json", "harskut_corridor.json"],
        kerb_towns=dict(files=[], circles=[(17.8730, 47.2626, 1200.0)]),         # Zirc
        country_corridors=dict(files=["harskut_corridor.json"], towns=[], circles=[]),
        wood_corridors=dict(files=["harskut_corridor.json"], band=200.0, rural_streets=True),
        mly_altitude=True, snap_roundabouts=True,
        water=True, town_extras=True,
    ),
    # merged map, Ajka extension region (v88, the driver 2026-12-09: "Ocs, Pula, Nagyvazsony and Urkut in, a round
    # whole map" + "more roads round Varoslod, Kislod"; split from Ajka so no Blender run passes ~11 GB): the ring
    # Padragkut - 7309 - Ocs - Pula - 77 - Nagyvazsony - 7308 - Urkut (back to Padragkut through Ajka, which the
    # footprint clip drops again), and 83 to Farkasgyepu / 83114 to Csehbanya / 73121 round Kislod and Varoslod.
    # Same origin / base as Ajka; whatever lies on Ajka's built terrain (cache_ajka/terrain_footprint.npz) is
    # dropped, so Ajka must be built first.
    "ajka_ext": dict(
        out_name="ajka_ext", title="Ocs - Pula - Nagyvazsony (merged map region)",
        desc="The south ring: Padragkut - Ocs - Pula - Nagyvazsony - Urkut, and the roads north of Kislod and Varoslod.",
        city="Nagyvazsony", geotags=["47.00", "17.65"],
        places=["Padragkút", "Öcs", "Pula", "Nagyvázsony", "Úrkút"],
        via=[], via_before={}, via_after={"Nagyvázsony": [(46.9963151, 17.7319289)]},      # the 77 / 7308 junction
        starts=[("Öcs", 47.0023727, 17.6135954), ("Pula", 46.9972518, 17.6482951),
                ("Nagyvázsony", 46.9890714, 17.7005873)],
        road_width=7.0, road_ref_w={"77": 7.0, "7309": 6.0, "7308": 6.5, "83": 6.5, "83114": 5.5, "73121": 5.6},
        town_centres=[], extra_osm=[],
        world_origin=(689700.0, 5220500.0), world_base=145,
        defer_to=[dict(footprint="../cache_ajka/terrain_footprint.npz", inset_cells=1)],
        fit_to=["out_ajka/ac_track/ajka_devecser_scenery.kn5"], footprint_out=True,
        dem_lidar=("../cache_ajka/lechner/Veszprem_DTM_25m_opendata_V1.tif", 23700),
        canopy_correction=False, width_scale=1.2, shoulder=False,
        profile_lambda=100.0, profile_pre_sigma=20.0, street_lambda=400.0,
        # the LiDAR model shows the stream bed under the bridges: no data there (bridges/v99/bridges.py)
        profile_ignore_km=[(0.485, 0.575), (7.931, 8.023), (41.480, 41.572)],
        open_streets=True, terrain_radius=400.0,
        open_areas=["south_ring_corridor.json"],
        kerb_towns=dict(files=[], circles=[(17.6985, 46.9835, 900.0)]),         # Nagyvazsony
        country_corridors=dict(files=["south_ring_corridor.json"], towns=[], circles=[]),
        wood_corridors=dict(files=["south_ring_corridor.json"], band=200.0, rural_streets=True),
        mly_altitude=True, snap_roundabouts=True,
        water=True, town_extras=True,
    ),
    # Ajka centre -> Kolontar -> Devecser centre on road 7339, back to Ajka on main road 8 and road 7308
    "ajka": dict(
        out_name="ajka_devecser", title="Ajka - Kolontar - Devecser",
        desc="Ajka - Kolontar - Devecser on road 7339, back on main road 8.",
        city="Ajka", geotags=["47.10", "17.50"],
        places=["Ajka", "Kolontár", "Devecser"],
        # the way back: road 8 (two points), then 7308 into Ajka
        via=[(47.112531, 17.450173), (47.135284, 17.520038), (47.134085, 17.546771), (47.120191, 17.544538),
             (47.113274, 17.552578)],
        via_before={}, via_after={},
        # the geocoded town points lie on side streets: pin them onto the main road (lat, lon)
        #   Ajka: Petofi Sandor utca (7339) in the centre, just west of where Fo ut (7308) comes back in
        #   Devecser: Kossuth Lajos utca (7324), between Szabadsag ter and Papai utca
        waypoint_fix={"Ajka": (47.104707, 17.558652), "Devecser": (47.104633, 17.436962)},
        # Street View: 7339 ~6.4 m with centre dashes only outside the towns; road 8 two 3.75 m lanes with solid edge
        # lines; 7308 (Ajka, Fo ut) ~7 m; 7324 (Devecser) ~6.5 m
        road_width=7.5, road_ref_w={"7339": 6.4, "8": 7.5, "7308": 7.0, "7324": 6.5, "77": 7.0, "7309": 6.0, "83": 6.5, "83114": 5.5}, plain_refs=("7339",),
        town_centres=[(47.1056579, 17.5587276), (47.104052, 17.4364185)],     # Ajka, Devecser
        extra_osm=["town_osm.json"],
        # scrub hedges beside 7339 (Street View survey every 250-500 m, 2022-23): (km from, km to, side, density)
        hedges=[(2.9, 4.9, "B", 1.0), (4.9, 5.6, "L", 1.0), (5.6, 6.15, "B", 1.0), (6.15, 6.4, "L", 1.0),
                (6.4, 7.2, "B", 1.0), (8.6, 9.9, "L", 1.0), (8.6, 9.9, "R", 0.45), (9.9, 11.3, "L", 0.9),
                (9.9, 11.3, "R", 0.4)],
        # W-beam guardrails on road 8 where it runs on an embankment (Street View 2023): (km from, km to, side)
        guardrails=[(16.35, 17.75, "B"), (17.75, 18.45, "L")],
        # road profile: lambda 100 on the LiDAR ground (the user, 2026-12-15 / 16, whole map; on 2026-11-17 100 +
        # surface swells had been too bumpy, but on the radar heights): the Bakony
        # setting, with real crests / dips that Street View confirmed kept at full height (profile_keep_km:
        # km from, km to, lambda there)
        profile_lambda=100.0, profile_pre_sigma=20.0,
        profile_keep_km=[(1.2, 2.45, 60.0),      # Tosok: the climb to the church (223 m) and down to the rail bridge
                         (3.95, 5.1, 60.0),      # after the level crossing: rise at km 4.45, then ~10 m down
                         (7.0, 7.7, 80.0),       # crest before Kolontar
                         (10.8, 12.0, 60.0),     # into Devecser: up to ~181 m, down to the Torna valley (~175 m)
                         (16.2, 17.4, 80.0)],    # road 8: the dip below the 215 m crest
        profile_ignore_km=[(2.450, 2.950), (6.379, 6.503), (12.649, 12.744), (16.660, 16.752), (22.851, 22.940)],     # rail bridge + embankment, then bridges
        # elevation: Lechner LiDAR bare-earth DTM 25 m (Veszprem county, EOV), Terrarium outside it (v85). The DTM has
        # no tree tops in it, so the radar canopy correction is off (it was the 7339 km 8.7-9.9 wood: +10 m in
        # Terrarium, flat in Street View and in the DTM)
        dem_lidar=("lechner/Veszprem_DTM_25m_opendata_V1.tif", 23700),
        world_base=145,            # merged map: the elevation base every region takes off Z (v85's own was 145)
        # merged map: Herend is built by Ajka and the Bakony region both; Ajka keeps what lies west of lon 17.762
        seam=dict(lon=17.762, lat_from=47.10, lat_to=47.16, keep="west"),
        canopy_correction=False,
        canopy_fix_km=[(8.7, 9.9)],     # (only used with canopy_correction, i.e. on the radar DEM)
        bare_spread_m=10.0,        # the white outer face of the red-mud reservoir dams (Street View, km 5.2)
        # open world: all streets of the towns and villages within the terrain are drivable (streets.py), with the
        # houses, lots and landmarks along them; the terrain reaches 1 km from the loop (OSM area cache: 1.15 km)
        open_streets=True, terrain_radius=1000.0,
        # the whole town of Ajka (OSM boundary, Nominatim): every street drivable, terrain around all of them
        open_areas=["ajka_boundary.json", "sarcsi_padrag_corridor.json", "urkut_kab_corridor.json", "east_corridor.json",
                    "sw_corridor.json"],
        street_lambda=400.0,
        # v76 (the driver): Ajka - Urkut (7308) and the village, Urkut - Szentgal - Herend (73115), road 8 from Ajka to
        # Herend with Kislod and Varoslod (73121 / 73122); Urkut, Kislod, Varoslod, Szentgal, Herend whole
        # (east_corridor.json: road lines 70 m wide + round village areas). Between the villages: country roads
        # with the woods of the tree cover 200 m either side
        # kerbs and footpaths: Ajka (its whole boundary), Devecser, Herend; the villages have grass / gravel edges
        # every carriageway wider by this factor (the driver, v84: "the roads are ~1.1 cars wide, 1.5-1.7 are wanted",
        # then 1.45; 1.2 since v98, again the driver's word)
        width_scale=1.2,
        kerb_towns=dict(files=["ajka_boundary.json"], circles=[(17.4364, 47.1041, 1300.0), (17.75138, 47.13426, 1060.0)]),
        # no pale limestone shoulder (that was road 8301 in the Bakony): here the grass meets the asphalt (Mapillary)
        shoulder=False,
        country_corridors=dict(files=["east_corridor.json", "sw_corridor.json"], towns=["ajka_boundary.json"],
                               circles=[(17.4364, 47.1041, 900.0)],          # Devecser (where 7317 starts)
                               ways=(310635016,)),      # 7308 Csingervolgy - Urkut: 5.9 km of forest, no houses
        wood_corridors=dict(files=["east_corridor.json", "sw_corridor.json"], band=200.0, rural_streets=True),
        # v78 (the driver): Ajka - Halimba - Szoc - Nyirad (7315), Nyirad - Pusztamiske - Devecser (7317), the villages
        # whole (sw_corridor.json); v88 (the driver): the south ring Ajka - Padragkut - Ocs - Pula (7309), Pula - Nagyvazsony
        # (77), back to Urkut on 7308, and round Kislod / Varoslod 83 to Farkasgyepu, 83114 to Csehbanya
        # (south_ring_corridor.json - built as its own region "ajka_ext", v88); Nyirad is the south-west corner: the roads leaving it further end at a closed
        # barrier (lat, lon, radius of the village area)
        closures=[(47.00387, 17.45055, 720.0)],
        # street heights from Mapillary photo GPS altitudes (cache_ajka/mly_alt.json, mly_alt.py): Csikolegelo's
        # hill is 8 m higher in Street View than in the 30 m elevation data
        mly_altitude=True, snap_roundabouts=True,
        city_centres=[(47.10753, 17.56138, 650.0)],          # Ajka Belvaros: 2-4 storey blocks, no village houses
        # Parkerdo: the forest road to the Sarcsi-kut (Jokai ut, Jokaibanya, the hairpins, the spring: asphalt forestry
        # road, "track" in OSM) and the Csinger valley road with its climb to the mining museum
        forest_roads=(513098553, 513098552, 350341900, 244955089, 414711595, 414711590, 119580349, 369690214, 414711582,
                      414711594, 369690216,
                      672533090, 368260880, 74329077,      # the asphalt forestry road from Sarcsi-kut down to 7309
                      371605644, 301607880, 112179497, 672533091, 1208695579, 684621315, 119580327, 672533089, 684621313, 889238368, 307937502, 684621312,   # Urkut - Kab-hegy - Sarcsi
                      # the Jokai mine's spoil heap (meddohanyo): the gravel road from Jokai ut past it, the tracks up
                      # and over the heap (the driver: "you can drive up it, brutally steep")
                      243268437, 371609578, 816800192, 1507392427, 816800193, 816800194),
        # gravel, not asphalt, and narrow: the spoil-heap road and tracks (aerial photo: pale gravel 3.5-4.5 m)
        gravel_ways=(243268437, 371609578, 816800192, 1507392427, 816800193, 816800194),
        way_widths={155338924: 5.0, 243268437: 4.5, 371609578: 3.6, 816800192: 3.6, 1507392427: 3.4, 816800193: 3.6, 816800194: 3.6},
        # the spoil heaps: the 30 m Terrarium data has them 4-8 m high; Copernicus GLO-30 (TanDEM-X) 20-35 m with
        # slopes near 50 % - its heights inside the OSM outlines, the relief over the hillside x1.4 (the 30 m data
        # rounds a narrow heap off and the woods round it lift the ground; the driver: "brutally steep")
        dem_patches=[dict(osm=816800186, blend=40.0, scale=1.4), dict(osm=816800185, blend=35.0, scale=1.4)],
        # an open forestry barrier (red-white boom swung aside) where the track starts up the heap (the driver)
        barriers=[dict(way=816800192, at_m=12.0, from_end=True, open=True)],     # (the way runs from the top down)
        touge=dict(name="Sarcsi touge", width=5.0, start=(5642.0, -2846.0), finish=(47.052352, 17.595971),
                   ways=(244955092, 513098553, 513098552, 350341900, 244955089, 414711595, 414711590, 119580349, 369690214,
                         414711582, 414711594, 369690216,
                         326129367, 326129364, 97541581, 988506071, 80675686, 424576833,
                         672533090, 368260880, 74329077,      # Sarcsi-kut - Padrag: forest road all the way
                         371605644, 301607880, 112179497, 672533091, 1208695579, 684621315, 119580327, 672533089, 684621313, 889238368, 307937502, 684621312,
                         369690212, 112179488, 308702992, 369690210, 307937496, 533313528),   # Urkut - Kab-hegy (the TV tower road) - Sarcsi
                   # (Mapillary 2019: a narrow forestry road, no markings, grass and bushes at its edges)
                   # the real forest roads have no delineators / chevrons (the 360 survey, v82): only on asphalt ones
                   dress=dict(delineators=False, chevrons=True),
                   widths={**{k: 4.2 for k in (244955092, 513098553, 513098552, 350341900, 244955089, 414711595, 414711590,
                                            119580349, 369690214, 414711582, 414711594, 369690216,
                                            672533090, 368260880, 74329077, 112179497, 672533091, 684621312,
                                            369690212, 112179488, 308702992, 369690210, 307937496, 533313528)},
                                **{k: 3.6 for k in (371605644, 301607880, 1208695579, 684621315, 119580327, 672533089,
                                                    684621313, 889238368, 307937502)}},
                   # Jokaibanya: the old mine's gravel yard beside the road (x, y, radius)
                   clearings=((6482.0, -4182.0, 52.0),),
                   # the jog of the road at Jokaibanya: bigger and sharper (the driver's word, 2026-11-26)
                   bends=((6450.0, -4186.0, 60.0, 2.2),),
                   # the foot of it: Bartok Bela utca, Jokai ut and the Csinger road meet on the flat and run straight
                   # for the first 300 m each (the driver's word; the elevation data had two humps there)
                   level=((5642.0, -2846.0, 300.0),),
                   route=(244955092, 513098553, 513098552, 350341900, 244955089, 414711595, 414711590, 119580349, 369690214,
                          414711582, 414711594, 369690216)),
        # places the driver knows (places.py): Szent Istvan u. 59 in Tosokberend - the yellow block of flats (ground
        # floor + 3, three staircases, balconies, red tiled roof), its 14 garages between it and the next block, the
        # slope down to them, the meadow; Kele u. 15 (family house, yard) and 15/A (small house, 2 parking places)
        known_places=dict(block=dict(osm=173682730, name="Szent Istvan u. 59", levels=4, stairs=3, roof_pitch=32.0,
                               balconies=True),
                    access=dict(way=173682869, aisle=993136330, lot=173682868, front=7.5, garages=14,
                                next_block=173682959),
                    houses=[dict(osm=1173411574, name="15"), dict(ms_at=(47.0980, 17.57442), name="15/A", small=True, parking=2)],
                    yard=("15", "15/A"),
                    # Ajka centre (the driver, Street View): the ten-storey towers D1, Y, Q, V1 (ground + 10), the
                    # five-storey row along Fo ut from M1 to P (ground + 5), the post office (D3)
                    # the point towers of Kossuth u. 10-14 (long shadows on the aerial photo, the driver's word)
                    levels={269597673: 11, 269597659: 11, 269597667: 11, 269597618: 11,
                            540610868: 11, 540610869: 11, 540610870: 11, 540610871: 11,
                            276220451: 6, 276220395: 6, 276220391: 6, 276220414: 6, 276220409: 6, 276220417: 6,
                            276220382: 6, 276220454: 6, 320460782: 2},
                    # the lights at Fo ut / Petofi u. / Csingeri ut / Beke u.: a free right turn with an island from
                    # the Tesco side into Petofi u., and from Csingeri ut into Beke u. (seen from above)
                    slips=[dict(at=(47.106916, 17.563859), a=895048067, b=54203976, da=36.0, db=32.0, apex=16.0),
                           dict(at=(47.106916, 17.563859), a=54145958, b=330378054, da=32.0, db=28.0, apex=15.0)]),
        # the loop turns through these junctions on the corner, not cutting across it (Petofi u. -> Fo ut)
        sharp_corners=[(47.106916, 17.563859, 7.5)],
        # flat in Street View, humps of 1-2 m in the 30 m radar data (the blocks of flats): the centre round the
        # lights of Fo ut / Petofi u. (lat, lon, radius m, blend m) - build_track.flat_zone_planes
        flat_zones=[(47.106916, 17.563859, 300.0, 150.0)],
        # the driver's cars (carmodels.py), in front of the garages of Szent Istvan u. 59, nose to the doors
        # country roads inside Ajka's boundary: no lamps or footpaths, trees along them (the Padrag - Tosok road)
        rural_ways=[98861840, 175586421, 175586423, 80675298,
                    300347499, 244955102, 1237496688, 244955086, 294906726, 294906725],   # 7309 south of Padragkut
        # the works road's bridge over the Padrag - Tosok road: the road runs under it in a cutting (the driver)
        # (every other bridge over a road or a railway comes from OSM by itself: bridges_auto.py)
        underpasses=[dict(bridge=424764399, road=98861840, depth=5.5, reach=75.0)],
        # the hills on the horizon (Somlo to the west, the Kab-hegy to the south-east): a coarse backdrop this far out
        backdrop_km=26.0,
        # merged map: no backdrop hills where the Bakony region has its own terrain (route + villages + Harskut road)
        backdrop_cut=tuple("cache_v100/ground_%s.npz" % k for k in ("bakony2", "ajka_ext", "papa", "veszprem")),
        # merged map v88: the cells this terrain covers (cache_ajka/terrain_footprint.npz) - the ajka_ext region
        # drops what it built on them, so Ajka keeps Ajka, Padragkut, Urkut, Kislod and Varoslod as they were
        footprint_out=True,
        # fuel stations' forecourts kept clear of trees (MOL by the Tesco, Shell, MPetrol) - (lat, lon, radius m)
        clear_spots=[(47.112167, 17.555417, 38.0), (47.1135113, 17.5496404, 30.0), (47.1185271, 17.5460779, 32.0),
                     (47.092, 17.5333333, 7.0)],          # the Tosok radio tower's compound
        # radio towers the driver knows: the top of Csikolegelo (the end of the gravel road above Lutra utca, a
        # fenced compound on the aerial photo) - (lat, lon, height m)
        radio_towers=[(47.0989356, 17.5775516, 45.0),
                      (47.0490311, 17.6537089, 219.0),                 # Kab-hegyi TV-torony (OSM: steel lattice, 219 m)
                      (47.0461897, 17.6567881, 133.0, "concrete"),    # the concrete radio tower beside it (133 m)
                      (47.092, 17.5333333, 40.0)],    # the end of Tosok towards Kolontar, left (the driver's point)
        # at the Bodé roundabout (the driver: Coop Kft, the bread factory, the timber yard): the halls OSM lacks
        # Microsoft footprints under the landmarks built here (ajka_landmarks.TRACED: the Coop hall)
        drop_buildings_at=((47.09377, 17.56271),),      # (the Microsoft ids move with every download)
        extra_buildings=[dict(name="Bode, kenyergyar", building="industrial", levels=2,     # A: the bread factory
                              poly=[(47.0941041, 17.564904), (47.0942502, 17.5655401), (47.0939241, 17.5656627),
                                    (47.0937859, 17.5650381)]),
                         dict(name="Bode, hall annex", building="industrial", levels=2,
                              poly=[(47.0943076, 17.5655401), (47.0943128, 17.5658926), (47.094125, 17.5659577),
                                    (47.0940728, 17.5656435)])],
        # woods with real trees round the spoil heap (the driver: "forest round the meddo"; elsewhere this far from
        # the loop a wood is only the canopy texture) - (lat, lon, radius m)
        wood_zones=[(47.07625, 17.5648, 560.0)],
        my_cars=dict(at="garages", cars=("superb", "octavia", "a6", "gs300", "is200")),
        water=True,                # lakes and streams with beds, water and culverts (water.py)
        town_extras=True,          # roundabouts, main-road junction arms, pylons, chimneys, tanks... (town_extras.py)
        # point-to-point sprints on the loop (the driver): from the last house of Tosok to the start of Devecser
        sprints=[dict(name="Tosokberend - Devecser", start=(47.09051, 17.532725), finish=(47.104639, 17.440337),
                      finish_back_m=650.0)],
        # start layouts (name, lat, lon): on the route, in driving order
        starts=[("Ajka", 47.104707, 17.558652), ("Ajka-Tosokberend", 47.097497, 17.538845),
                ("Kolontar", 47.085300, 17.474900), ("Devecser", 47.104639, 17.440337),
                ("Devecser road 8", 47.114227, 17.457677), ("Road 8 Ajka junction", 47.138081, 17.528416),
                ("Bakonygyepes", 47.134115, 17.546780), ("Ajka Fo ut", 47.116847, 17.546708)],
    ),
}
if NAME == "papa":                                  # the north ring (its entry is kept in papa_cfg.py): built last
    import papa_cfg
    TRACKS["papa"] = dict(papa_cfg.ENTRY,
                          defer_to=[dict(footprint="../cache_ajka/terrain_footprint.npz", inset_cells=1),
                                    dict(footprint="../cache_ajka_ext/terrain_footprint.npz", inset_cells=1),
                                    # v100: papa meets bakony2 at Beb and Csot
                                    dict(footprint="../cache_bakony2/terrain_footprint.npz", inset_cells=1)],
                          fit_to=["out_ajka/ac_track/ajka_devecser_scenery.kn5", "out_ajka_ext/ac_track/ajka_ext_scenery.kn5",
                                  "out_bakony2/ac_track/bakony_region_scenery.kn5"])
if NAME == "veszprem":                              # v100: the new region, built last (its entry is kept in veszprem_cfg.py)
    import veszprem_cfg
    TRACKS["veszprem"] = dict(veszprem_cfg.ENTRY)
if NAME in TRACKS:                                  # v100: the corridors of the last roads (ajka_ext, bakony2)
    import v100_extra
    v100_extra.apply(NAME, TRACKS[NAME])
if NAME not in TRACKS and os.path.exists(os.path.join(HERE, NAME + "_cfg.py")):          # a region with a file of its own (the Balaton map: bal_west ...)
    TRACKS[NAME] = dict(__import__(NAME + "_cfg").ENTRY)
if NAME not in TRACKS:
    raise SystemExit("unknown TRACK %r (have: %s)" % (NAME, ", ".join(TRACKS)))
if NAME in ("ajka", "ajka_ext", "bakony2", "papa"):                    # v103: v102's rules for main roads and signs, photo heights, rails, paint everywhere
    TRACKS[NAME].setdefault("main_roads", True)
    TRACKS[NAME].setdefault("sign_plan", True)
T = TRACKS[NAME]
if NAME in ("ajka", "bakony2", "ajka_ext", "papa", "veszprem"):          # v91: the real fuel stations of this region (fuel.py)
    T["fuel_stations"] = NAME
# the projected frame of the map (metres) and its country: UTM 33N / Hungary unless the map says otherwise
CRS = int(T.get("crs", 32633))
COUNTRY = T.get("country", "Hungary")
CACHE = os.path.join(HERE, "cache" if NAME == "bakony" else "cache_" + NAME)
OUT = os.path.join(HERE, "out" if NAME == "bakony" else "out_" + NAME)
