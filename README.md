# AssettoCorsa_Ajka_MapGen

An open-world Assetto Corsa track of Ajka (Hungary) and the loop Ajka – Tósokberénd – Kolontár – Devecser – main road 8,
generated headless in Blender from open data: every street of Ajka drivable, the Parkerdő / Sárcsi forest roads, the
Úrkút – Kab-hegy and Sárcsi – Padrag forest roads, buildings, trees, railway crossings, the landmarks of the town.

**Map releases:** every built version of the track is a GitHub release (`v39` … `v72`), with the Content Manager zip
(`ajka_devecser_cm_vNN.zip`) attached. Install it with Content Manager (drag the zip onto it) or unpack it into
`assettocorsa/content/tracks/`. Custom Shaders Patch is recommended (night lights, flashing tower beacons, grass FX,
traffic).

## Layouts

| | |
|---|---|
| 01–08 | the loop, starting at Ajka, Tósokberénd, Kolontár, Devecser, road 8, Bakonygyepes, Ajka Fő út |
| 09 | sprint Tósokberénd – Devecser (A to B, timed) |
| 10 | Sárcsi touge: Bódé/Csinger/Jókai junction – Sárcsi-kút (A to B, timed) |
| 11 | traffic (AI on the right-hand lane at the speed limits) |

## Building

Requirements: Blender 5.x (its bundled Python with numpy, pyproj, Pillow, matplotlib), internet access for the data.

```
TRACK=ajka ./blender.exe -b --python bakony_ac/build_track.py > bakony_ac/out_ajka/build.log 2>&1
```

about 35 minutes; the outputs are written to `out_ajka/` (`ajka_devecser.blend`, `ac_track/`, `ajka_devecser_cm.zip`).
The map's settings are in `trackcfg.py` (`TRACKS["ajka"]`).

Optional data keys (not in the repository, put them next to the scripts):
- `mapillary_token.txt` – a Mapillary client token (street-level photo altitudes and features)

## Data and licences

- Code: GPL-3.0 (see `LICENSE`).
- Map data © OpenStreetMap contributors, ODbL 1.0; building footprints partly from Microsoft Global ML Building
  Footprints (ODbL).
- Elevation: Lechner Knowledge Center (Lechner Tudásközpont) LiDAR bare-earth DTM, 25 m, Veszprém county (CC BY 4.0);
  Mapzen/AWS Terrain Tiles (Terrarium; SRTM, Copernicus and others) as fallback.
- Street-level data: Mapillary (CC BY-SA 4.0).
- Land cover: ESA WorldCover 2021 (CC BY 4.0), Copernicus tree cover.
- Textures: ambientCG and Poly Haven (CC0); car models after the Getoutlines blueprints (CC BY 4.0).
- Aerial photos and Google Street View were used only to look and to measure (road widths, footprints, heights); no
  imagery from them is part of the track or of this repository.
