"""
teleport.py - the teleport list (a CSP track script; not yet tried in the game) put into a finished track folder or taken out again.
    teleport.py on|off <track dir>
One start per place, 15 m down the layout's AI line. Off removes the script file and its block in extension/ext_config.ini; nothing else knows of it.
"""
import glob
import json
import os
import re
import struct
import sys

import numpy as np

NM={"01_ajka":"Ajka","02_ajka_tosokberend":"Tósokberend","03_kolontar":"Kolontár","04_devecser":"Devecser","07_bakonygyepes":"Bakonygyepes","01_ocs":"Öcs","02_pula":"Pula","03_nagyvazsony":"Nagyvázsony","02_bakonybel":"Bakonybél","04_penzesgyor":"Pénzesgyőr","05_zirc":"Zirc","07_csesznek":"Csesznek","09_veszpremvarsany":"Veszprémvarsány","13_papateszer":"Pápateszér","01_bakonykoppany":"Bakonykoppány","01_noszlop":"Noszlop","02_papa":"Pápa","03_bakonyjako":"Bakonyjákó","10_sarcsi_touge":"Sarcsi szerpentin"}
LUA = """-- teleport points: an app called Teleport in the app bar
local P = {
%s
}
local msg = ''
local function go(p)
  if not physics.allowed() then msg = 'A CSP nem engedi a teleportot'; return end
  physics.setCarPosition(0, vec3(p[2], p[3] + 0.3, p[4]), vec3(p[5], 0, p[6]))
  msg = p[1]
end
local function list()
  ui.text('Teleport   ' .. (physics.allowed() and 'kész' or 'nincs engedély'))
  for i = 1, #P do
    if ui.button(P[i][1], vec2(170, 24)) then go(P[i]) end
    if i %% 2 == 1 then ui.sameLine(190) end
  end
  ui.newLine()
  ui.text(msg)
end
ui.addSettings({ icon = ui.Icons.Settings, name = 'Teleport', id = 'ajka_teleport', category = 'main',
  size = { default = vec2(390, 380), min = vec2(390, 380), max = vec2(390, 600) } }, list)
function script.update(dt) end
ac.log('ajka teleport script loaded, physics allowed: ' .. tostring(physics.allowed()))
"""
MARK = "; --- teleport (teleport.py) ---"


def _allow(D, yes):
    """CSP's own switch for scripts that may move the car, in every layout's surfaces.ini"""
    for p in glob.glob(D + "/*/data/surfaces.ini"):
        t = open(p, encoding="utf-8", newline="").read()
        n = "\r\n" if "\r\n" in t else "\n"
        u = re.sub(r"ALLOW_TRACK_SCRIPTS *= *\d+\r?\n", "", t)
        if yes:
            u = u.replace("[_SCRIPTING_PHYSICS]", "[_SCRIPTING_PHYSICS]" + n + "ALLOW_TRACK_SCRIPTS=1", 1)
            if "ALLOW_TRACK_SCRIPTS" not in u:
                u = u.rstrip("\r\n") + n + n + "[_SCRIPTING_PHYSICS]" + n + "ALLOW_TRACK_SCRIPTS=1" + n
        if u != t:
            write(p, u)


def off(D):
    c, f = D + "/extension/ext_config.ini", D + "/extension/teleport.lua"
    s = open(c, encoding="utf-8", newline="").read()
    s2 = re.sub(r"(?:\n\n)" + re.escape(MARK) + r".*?" + re.escape(MARK) + r"(\r?\n)?", "", s, flags=re.S)
    if s2 != s:
        write(c, s2)
    if os.path.exists(f):
        os.remove(f)
    _allow(D, False)


def write(p, s):                                              # a new file: the old one may be a hard link to another version
    with open(p + ".new", "w", encoding="utf-8", newline="") as h:
        h.write(s)
    os.replace(p + ".new", p)


def on(D):
    off(D)
    P = []
    for k, n in NM.items():
        f = D + "/%s/ai/fast_lane.ai" % k
        if not os.path.exists(f):
            continue
        b = open(f, "rb").read()
        c = struct.unpack_from("<i", b, 4)[0]
        A = np.frombuffer(b, "<f4", c * 5, 16).reshape(c, 5)[:, :3]
        d = A[8] - A[3]
        d = d / np.linalg.norm(d)
        P.append("  {%s, %.2f, %.2f, %.2f, %.4f, %.4f}," % (json.dumps(n, ensure_ascii=False), *A[3], d[0], d[2]))
    try:                                                      # the special starts (spots.py): from their own start place
        import spots
        for o in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache_shared/spots.json"), encoding="utf-8")):
            f = D + "/layout_%s.kn5" % o["slug"]
            if os.path.exists(f):
                m = dict(spots.dummies(f))["AC_START_0"]
                P.append("  {%s, %.2f, %.2f, %.2f, %.4f, %.4f}," % (json.dumps(o["name"], ensure_ascii=False), *m[3][:3], m[2][0], m[2][2]))
    except Exception as e:  # noqa
        print("teleport: special places left out:", e)
    write(D + "/extension/teleport.lua", LUA % "\n".join(P))
    c = D + "/extension/ext_config.ini"
    write(c, open(c, encoding="utf-8", newline="").read() + "\n\n" + MARK + "\n[SCRIPT_...]\nACTIVE = 1\nSCRIPT = 'teleport.lua'\n" + MARK + "\n")
    _allow(D, True)
    print("teleport: %d places" % len(P))


if __name__ == "__main__":
    {"on": on, "off": off}[sys.argv[1]](sys.argv[2])
