"""papa_run.py <script.py> [args] - runs a bakony_ac script for the "papa" region: trackcfg is loaded with papa_cfg.ENTRY
added, trackcfg.py itself stays as it is. Special scripts: "alt" (Mapillary altitudes), "caches" (osm_api cuts)."""
import json, os, runpy, sys, types
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["TRACK"] = "papa"
import papa_cfg
src = open(os.path.join(HERE, "trackcfg.py"), encoding="utf-8").read()
mark = "if NAME not in TRACKS:"
assert src.count(mark) == 1
m = types.ModuleType("trackcfg")
m.__file__ = os.path.join(HERE, "trackcfg.py")
m._PAPA = papa_cfg.ENTRY
sys.modules["trackcfg"] = m
exec(compile(src.replace(mark, 'TRACKS.setdefault("papa", _PAPA)\n' + mark), m.__file__, "exec"), m.__dict__)
assert os.path.basename(m.CACHE) == "cache_papa", m.CACHE
what = sys.argv[1]
if what == "alt":
    import mly_alt as M
    b = json.load(open(os.path.join(m.CACHE, "osm_area.json"), encoding="utf-8"))["bbox"]
    M.fetch(b)
    print("mly_alt images", len(M.fetch(None)))
elif what == "caches":
    import osm_api
    osm_api.write_caches(json.load(open(os.path.join(m.CACHE, "route.json"))), m.T["town_centres"])
else:
    sys.argv = sys.argv[1:]
    runpy.run_path(os.path.join(HERE, what), run_name="__main__")
