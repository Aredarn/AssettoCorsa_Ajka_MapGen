"""after v102's chain: the Balaton hooks (bridges/balaton/HOROG.md), the same text as bridges/balaton/box_bal.py puts in; a region's own dual file. Copies: bridges/bak102/*.bal"""
import shutil, sys
H = "G:/SteamLibrary/steamapps/common/Blender/bakony_ac/"
OUT = {}


def put(f, pairs):
    s = open(H + f, encoding="utf-8", newline="").read(); nl = "\r\n" if "\r\n" in s else "\n"
    for a, b in pairs:
        a, b = a.replace("\n", nl), b.replace("\n", nl); assert s.count(a) == 1, (f, s.count(a), a[:60]); s = s.replace(a, b)
    compile(s, f, "exec"); OUT[f] = s


k = "if NAME not in TRACKS:\n"
put("trackcfg.py", [(k, 'if NAME not in TRACKS and os.path.exists(os.path.join(HERE, NAME + "_cfg.py")):          # a region with a file of its own (the Balaton map: bal_west ...)\n'
                        '    TRACKS[NAME] = dict(__import__(NAME + "_cfg").ENTRY)\n' + k)])
a = '            log("water skipped:", e)\n            traceback.print_exc()\n            WAT = None\n'
b = "    PAVE_IDX = (landuse_build.BASE + len(landuse_build.MATS)) if lu is not None else None\n"
put("build_track.py", [(a, a + '''    if TC.T.get("big_lake") and TC.T.get("water") and det_prep is not None:      # the Balaton's shore line in the ground (bal_lake.py)
        try:
            import bal_lake as _BL
            pts, zp = _BL.terrain(pts, zp, E_w, inside_w, WAT, log=log)
        except Exception as e:  # noqa
            import traceback
            log("Balaton shore skipped:", e)
            traceback.print_exc()
'''), (b, '''    if lu is not None and TC.T.get("big_lake"):                       # mud under the lake
        import bal_lake as _BL
        tcls = _BL.classes(tcls, cen)
''' + b)])
a = "        # v101: a road under a dual carriageway's bridge needs it this much higher"
put("dual.py", [(a, '''        # a region's own divided roads (the Balaton map: dual_bal_fured.json, the form of dual.json); after the shared ones, so that
        # the numbers in dual_clear.json stay
        f3 = os.path.join(HERE, "cache_shared", "dual_%s.json" % os.environ.get("TRACK", "-"))
        if os.path.exists(f3):
            for c in json.load(open(f3)):
                P = np.array(c["P"])
                _C.append(dict(P=P, n=_normal(P), L=_arc(P), sep=np.array(c["sep"]), z=np.array(c["z"]),
                               ways={int(k): float(v) for k, v in c["ways"].items()}, meet=c["meet"]))
''' + a)])
if "--write" in sys.argv:
    for f, s in OUT.items():
        shutil.copy2(H + f, H + "bridges/bak102/" + f + ".bal"); open(H + f, "w", encoding="utf-8", newline="").write(s); print("written", f, len(s))
else: print("fits:", {f: len(s) for f, s in OUT.items()})
