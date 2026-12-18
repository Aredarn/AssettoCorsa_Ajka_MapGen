"""v100_extra.py - the corridor files of the v100 roads that go into ajka_ext and bakony2, added to their trackcfg entries: apply(NAME, T).
For trackcfg.py (map-build-2):  import v100_extra; v100_extra.apply(NAME, TRACKS[NAME])"""
FILES = {"ajka_ext": ["south_corridor.json"], "bakony2": ["v100_corridor.json"]}
REFS = {"ajka_ext": {"7311": 5.5, "73304": 5.5}, "bakony2": {"83111": 5.0}}
GRAVEL = {"bakony2": (104700608, 436682861, 675663278)}          # 83111 Penzesgyor - Harskut: "compacted, grade2, horrible" in OSM; 292629101 is (bad) asphalt


def apply(name, T):
    for f in FILES.get(name, ()):
        if f not in T["open_areas"]:
            T["open_areas"] = list(T["open_areas"]) + [f]
        for k in ("country_corridors", "wood_corridors"):
            if f not in T[k]["files"]: T[k] = dict(T[k], files=list(T[k]["files"]) + [f])
    T["road_ref_w"] = dict(REFS.get(name, {}), **T.get("road_ref_w", {}))
    if name in GRAVEL: T["gravel_ways"] = tuple(dict.fromkeys(tuple(T.get("gravel_ways", ())) + GRAVEL[name]))
