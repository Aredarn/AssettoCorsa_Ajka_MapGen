"""rainfx.py on|off <merged track dir> - wet roads and puddles when it rains: CSP's own RainFX, one [RAIN_FX] block in extension/ext_config.ini (no script, no
mesh; nothing happens in dry weather). Written once for the merged map. Names that the map has not are ignored by CSP. Form: ks_highlands.ini of CSP."""
import re, sys
import teleport as TP
MARK = "; --- rain (rainfx.py) ---"
ROAD = ["road_asphalt", "road_asphalt_b", "road_asphalt_r", "det_asphalt", "det_street", "det_streetm", "det_streetr", "det_street_old", "det_patch", "det_pothole", "det_xing_panel", "det_fs"]
SOAK = ROAD + ["det_concrete", "det_paver", "det_fs_paver", "det_kerb", "terrain_paving", "road_shoulder", "det_gravel", "det_track"]
SMOOTH = ["det_metal", "det_car", "det_car_a6", "det_car_superb", "det_car_octavia", "det_car_gs300", "det_car_is200", "det_glass", "det_window", "det_rail", "det_signback"]
ROUGH = ["terrain_grass", "terrain_meadow", "terrain_forest", "terrain_alfalfa", "terrain_canopy", "det_lawn"]
def run(D, yes):
    p = D + "/extension/ext_config.ini"; s = open(p, encoding="utf-8", newline="").read()
    t = re.sub(r"\n\n" + re.escape(MARK) + r".*?" + re.escape(MARK) + r"\n", "", s, flags=re.S)
    assert "[RAIN_FX]" not in t, "another RAIN_FX block is in the file"
    if yes:
        t += "\n\n%s\n[RAIN_FX]\nPUDDLES_MATERIALS = %s\nSOAKING_MATERIALS = %s\nSMOOTH_MATERIALS = %s\nROUGH_MATERIALS = %s\nLINES_MATERIALS = det_paint\n%s\n" % (MARK, *(", ".join(v) for v in (ROAD, SOAK, SMOOTH, ROUGH)), MARK)
    if t != s: TP.write(p, t)
if __name__ == "__main__": run(sys.argv[2], sys.argv[1] == "on")
