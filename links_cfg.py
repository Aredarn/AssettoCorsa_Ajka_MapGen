"""links_cfg.py - trackcfg entry of the v100 region "links" (the north-west links). Nothing imports it by itself: v100_run.py puts it in."""
G = "../cache_shared/ground_%s.npz"
ENTRY = dict(
    out_name="links_region", title="Ajka - Noszlop, Papa - Csot - Ugod, Ganna (merged map region)",
    desc="8401 Ajka - Noszlop, 8409 to Ganna and Dobronte, 832 Papa - Csot, 8303 Beb - Ugod - Nagytevel - Adasztevel - Papa.",
    city="Papa", geotags=["47.31", "17.56"], places=["Noszlop", "Ganna", "Csót", "Ugod", "Adásztevel"],
    via=[], via_before={}, via_after={},
    starts=[("Magyarpolany junction", 47.1600, 17.5180), ("Ganna", 47.2386078, 17.5337247), ("Ugod", 47.3199687, 17.6001298), ("Adásztevel", 47.3022994, 17.5424024)],
    road_width=6.5, road_ref_w={"8401": 6.0, "8402": 6.0, "8409": 6.0, "84102": 5.5, "832": 7.0, "8301": 6.0, "8303": 6.0, "83": 6.5, "8": 7.5, "84101": 5.5, "83115": 5.5, "83123": 5.6, "73121": 5.6, "73122": 5.6},
    town_centres=[], extra_osm=["town_osm.json"],
    world_origin=(689700.0, 5220500.0), world_base=145,
    defer_to=[dict(footprint="../cache_ajka/terrain_footprint.npz", inset_cells=1)] + [dict(footprint=G % k, inset_cells=1) for k in ("ajka_ext", "bakony2", "papa")],
    fit_to=["out_merged/ajka_bakony/%s_scenery.kn5" % k for k in ("ajka_devecser", "ajka_ext", "bakony_region", "papa_region")],      # v99 final (the rim-patched files are only there)
    dem_lidar=("../cache_ajka/lechner/Veszprem_DTM_25m_opendata_V1.tif", 23700), canopy_correction=False, width_scale=1.2, shoulder=False,
    profile_lambda=100.0, profile_pre_sigma=20.0, street_lambda=400.0, profile_ignore_km=[],       # bridges: to fill in before the build
    open_streets=True, terrain_radius=400.0, open_areas=["links_corridor.json"], kerb_towns=dict(files=[], circles=[]),
    country_corridors=dict(files=["links_corridor.json"], towns=[], circles=[]), wood_corridors=dict(files=["links_corridor.json"], band=200.0, rural_streets=True),
    mly_altitude=True, snap_roundabouts=True, water=True, town_extras=True, footprint_out=True,
)
