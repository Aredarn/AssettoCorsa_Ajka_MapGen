"""how strong may the loop's height filter be on LiDAR ground: the build's own l1_trend_closed on the DTM every 10 m"""
import ast, json, numpy as np
src = open("build_track.py", encoding="utf-8").read(); T = ast.parse(src)
ns = {"np": np, "math": __import__("math"), "log": print}
want = {"l1_trend_closed", "gauss_closed", "_banded_ldl_solve"}
for n in T.body:
    if isinstance(n, ast.FunctionDef) and n.name in want: exec(compile(ast.Module([n], []), "b", "exec"), ns)
d = json.load(open("cache_papa/dtm_profile.json")); s = np.array(d["s_m"], float); z = np.array(d["z"], float)
L = s[-1] + 10.0
m = (s >= 1500) & (s <= 50100)
def rep(nm, f):
    e = (f - z)[m]; g = np.diff(f)[m[:-1]] / 10.0 * 100; k = np.abs(np.diff(f, 2))[m[1:-1]] / 100.0
    print("%-26s RMS %.2f med %.2f p90 %.2f p99 %.2f max %.2f | <1 m %.1f%% | grade p95 %.1f max %.1f | bend p95 1/%.0f p99 1/%.0f max 1/%.0f m | up+down %.0f" % (
        nm, np.sqrt((e**2).mean()), np.median(abs(e)), *np.quantile(abs(e), [.9, .99]), abs(e).max(), 100 * (abs(e) < 1).mean(),
        np.quantile(abs(g), .95), abs(g).max(), 1 / max(np.quantile(k, .95), 1e-9), 1 / max(np.quantile(k, .99), 1e-9), 1 / k.max(), abs(np.diff(f)[m[:-1]]).sum()), flush=True)
rep("raw DTM", z)
for pre, lam in ((20, 500), (20, 200), (20, 100), (20, 50), (20, 25), (20, 10), (30, 50), (30, 25), (15, 50)):
    rep("pre %d lambda %d" % (pre, lam), ns["l1_trend_closed"](z, s, L, float(lam), pre_sigma_m=float(pre)))
for sg in (15, 25, 35): rep("gauss %d m only" % sg, ns["gauss_closed"](z, sg / 10.0))
