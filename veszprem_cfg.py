"""links_cfg.py - trackcfg entry of the v100 region "veszprem". Nothing imports it by itself: v100_run.py puts it in."""
G = "../cache_%s/terrain_footprint.npz"          # written by the region's own v100 build
ENTRY = dict(
    out_name="veszprem_region", title="Veszprem (merged map region)",
    desc="Marko - Veszprem - Zirc on 82, Veszprem - Nagyvazsony on 77, the city centre.",
    city="Veszprem", geotags=["47.09", "17.91"], places=["Márkó", "Veszprém", "Gyulafirátót", "Eplény", "Zirc"],
    via=[], via_before={}, via_after={}, starts=[("Veszprem", 47.0933, 17.9080), ("Gyulafiratot", 47.1400, 17.9440), ("Epleny", 47.2060, 17.9130)],
    road_width=7.0, road_ref_w={"8": 7.5, "82": 7.5, "77": 7.0, "8313": 6.5, "80610": 7.0, "830": 7.0, "83111": 6.0, "8301": 6.0},
    town_centres=[(47.0933, 17.9080)], extra_osm=["town_osm.json"],
    world_origin=(689700.0, 5220500.0), world_base=145,
    defer_to=[dict(footprint="../cache_ajka/terrain_footprint.npz", inset_cells=1)] + [dict(footprint=G % k, inset_cells=1) for k in ("ajka_ext", "bakony2")],
    fit_to=["out_ajka/ac_track/ajka_devecser_scenery.kn5", "out_ajka_ext/ac_track/ajka_ext_scenery.kn5", "out_bakony2/ac_track/bakony_region_scenery.kn5"],      # the v100 builds of the three regions
    dem_lidar=("../cache_ajka/lechner/Veszprem_DTM_25m_opendata_V1.tif", 23700), canopy_correction=False, width_scale=1.2, shoulder=False,
    profile_lambda=100.0, profile_pre_sigma=20.0, street_lambda=400.0, profile_ignore_km=[(7.188, 7.278), (10.850, 11.000), (14.086, 14.204), (14.756, 14.854), (17.436, 17.552), (29.170, 29.270), (59.082, 59.172)],       # bridges + 40 m, km of route.json: check on the build's own km (papa_ignore_km.py)
    open_streets=True, terrain_radius=400.0, open_areas=["veszprem_corridor.json"], kerb_towns=dict(files=[], circles=[(17.9080, 47.0950, 3500.0)]),
    country_corridors=dict(files=["veszprem_corridor.json"], towns=[], circles=[(17.9080, 47.0950, 3500.0)]), wood_corridors=dict(files=["veszprem_corridor.json"], band=200.0, rural_streets=True),
    main_roads=True, sign_plan=True,          # v102: mainroads.py, signplan.py
    mly_altitude=True, snap_roundabouts=True, water=True, town_extras=True, footprint_out=True,
    # v101: hills round Veszprem out to 16 km (Ajka's 26 km backdrop ends 4-8 km west of the city; beyond the corridors there was sky,
    # the driver's picture 2026-12-18). Left out: Ajka's disk (v100_backdrop.py) and the other regions' ground. 16 km: not over Balaton
    backdrop_km=16.0,
    backdrop_cut=("cache_v100/backdrop_ajka_disk.npz",) + tuple("cache_v100/ground_%s.npz" % k for k in ("bakony2", "ajka_ext", "papa")),
)
