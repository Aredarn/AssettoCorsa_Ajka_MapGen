"""
papa_cfg.py - the "papa" region's trackcfg entry, kept apart until map-build-2 (owner of trackcfg.py) takes it over.
Nothing imports it by itself: papa_run.py puts it into trackcfg's TRACKS at run time.
"""
ENTRY = dict(
    out_name="papa_region", title="Devecser - Noszlop - Papa - Farkasgyepu (merged map region)",
    desc="The north ring: Devecser - Noszlop - Papa on 8402, back on main road 83 to Farkasgyepu and Varoslod.",
    city="Papa", geotags=["47.33", "17.47"],
    places=["Devecser", "Noszlop", "Pápa", "Farkasgyepű", "Városlőd"],
    via=[], via_before={}, via_after={},
    starts=[("Noszlop", 47.1811, 17.4583), ("Pápa", 47.3285, 17.4694), ("Bakonyjákó", 47.2262, 17.5960)],
    road_width=7.0, road_ref_w={"8401": 6.0, "8409": 6.0, "84102": 5.5, "832": 7.0, "8301": 6.0, "84101": 5.5, "83115": 5.5, "83123": 5.6, "8402": 6.0, "83": 6.5, "8303": 7.0, "7324": 6.5, "8": 7.5, "73121": 5.6, "73122": 5.6},
    town_centres=[(47.3290, 17.4672)], extra_osm=["town_osm.json", "papa_extra.json"],
    world_origin=(689700.0, 5220500.0), world_base=145,
    defer_to=[dict(footprint="../cache_ajka/terrain_footprint.npz", inset_cells=1),
              dict(footprint="../cache_shared/ground_ajka_ext.npz", inset_cells=1)],
    dem_lidar=("../cache_ajka/lechner/Veszprem_DTM_25m_opendata_V1.tif", 23700),
    canopy_correction=False, width_scale=1.2, shoulder=False,
    profile_lambda=100.0, profile_pre_sigma=20.0, street_lambda=400.0,
    # the LiDAR model shows the stream bed under the bridges: no data there, the road spans from bank to bank (papa_ignore_km.py)
    profile_ignore_km=[(2.946, 3.04), (5.357, 5.448), (9.109, 9.196), (9.957, 10.046), (16.553, 16.651), (19.754, 19.848), (23.016, 23.106), (37.635, 37.726), (45.268, 45.374), (46.248, 46.352)],
    open_streets=True, terrain_radius=400.0,
    open_areas=["papa_corridor.json", "links_corridor.json"],
    kerb_towns=dict(files=[], circles=[(17.4672, 47.3250, 2200.0)]),          # Papa
    country_corridors=dict(files=["papa_corridor.json", "links_corridor.json"], towns=[], circles=[(17.4672, 47.3250, 2200.0)]),
    wood_corridors=dict(files=["papa_corridor.json", "links_corridor.json"], band=200.0, rural_streets=True),
    mly_altitude=True, snap_roundabouts=True, water=True, town_extras=True,
    footprint_out=True,                        # the merge cuts Ajka's horizon hills under this region's ground
)
