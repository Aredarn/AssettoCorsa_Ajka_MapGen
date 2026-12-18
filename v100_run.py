"""v100_run.py <region> <script.py> [args] - runs a bakony_ac script for a v100 region: trackcfg is loaded with <region>_cfg.ENTRY added,
trackcfg.py itself stays as it is. Special scripts: "alt" (Mapillary altitudes), "caches" (osm_api cuts), "check" (config only)."""
import importlib, json, os, runpy, sys, types
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); NAME = sys.argv[1]; os.environ["TRACK"] = NAME
src = open(os.path.join(H, "trackcfg.py"), encoding="utf-8").read(); mark = "if NAME not in TRACKS:"; assert src.count(mark) == 1
m = types.ModuleType("trackcfg"); m.__file__ = os.path.join(H, "trackcfg.py"); m._V100 = importlib.import_module(NAME + "_cfg").ENTRY if os.path.exists(os.path.join(H, NAME + "_cfg.py")) else None; sys.modules["trackcfg"] = m
exec(compile(src.replace(mark, "if _V100 and NAME not in TRACKS: TRACKS[NAME] = _V100\nif NAME in TRACKS:\n    import v100_extra; v100_extra.apply(NAME, TRACKS[NAME])\n" + mark), m.__file__, "exec"), m.__dict__); assert os.path.basename(m.CACHE) == "cache_" + NAME, m.CACHE
w = sys.argv[2]
if w == "check": print(m.CACHE, m.OUT, {k: v for k, v in m.T.items() if k in ("width_scale", "profile_lambda", "fit_to", "defer_to")})
elif w == "alt":
    # Mapillary altitudes of the tiles that the new corridors touch, added to the region's mly_alt.json
    import numpy as np, mly_alt as M
    fp = m.CACHE + "/mly_alt.json"; have = json.load(open(fp, encoding="utf-8")) if os.path.exists(fp) else []; T_ = M.TILE; tiles = set(); K = {tuple(r[:3]) for r in have}; n0 = len(have); bad = 0
    for f in sys.argv[3:]:
        d = json.load(open(os.path.join(m.CACHE, f), encoding="utf-8"))
        for l in d["lines"]:
            for (a, b), (c, e) in zip(l, l[1:]):
                for q in np.linspace(0, 1, 1 + int(max(abs(c - a), abs(e - b)) / .002)): tiles.add((int((a + q * (c - a)) // T_), int((b + q * (e - b)) // T_)))
        for lo, la, r in d["circles"]:
            tiles |= {(i, j) for i in range(int((lo - r / 75800) // T_), int((lo + r / 75800) // T_) + 1) for j in range(int((la - r / 111320) // T_), int((la + r / 111320) // T_) + 1)}
    for i, j in sorted(tiles):
        try: r = M.M._get("/images", {"bbox": "%.5f,%.5f,%.5f,%.5f" % (i * T_, j * T_, (i + 1) * T_, (j + 1) * T_), "fields": "id,geometry,altitude,sequence,captured_at", "limit": 2000})
        except Exception as ex: bad += 1; print("tile failed", type(ex).__name__); continue
        for im in r.get("data", []):
            if im.get("altitude") is None or not im.get("geometry"): continue
            lo, la = im["geometry"]["coordinates"][:2]; v = [round(lo, 7), round(la, 7), round(float(im["altitude"]), 2), im.get("sequence"), im.get("captured_at")]
            if tuple(v[:3]) not in K: K.add(tuple(v[:3])); have.append(v)
    json.dump(have, open(fp, "w", encoding="utf-8")); print("mly_alt: %d tiles (%d failed), %d -> %d images" % (len(tiles), bad, n0, len(have)))
elif w == "caches":
    import osm_api; osm_api.write_caches(json.load(open(m.CACHE + "/route.json")), m.T["town_centres"])
else: sys.argv = sys.argv[2:]; runpy.run_path(os.path.join(H, w), run_name="__main__")
