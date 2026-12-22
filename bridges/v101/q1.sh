# q1.sh: after cover: horizon kn5, overlap checks on the five v100 sceneries (read only). Marker bridges/v101/q1.done
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; P=../5.3/python/bin/python.exe; V=bridges/v101
tasklist | grep -qi "acs.exe" && { echo "game runs" > $V/q1.done; exit 1; }
mkdir -p out_boxtest/hz
bash run_heavy.sh horizon $P $V/horizon.py $V/cov100.npz out_boxtest/hz/horizon_scenery.kn5 15 > $V/horizon.log 2>&1
for r in ajka_devecser ajka_ext bakony_region papa_region veszprem_region; do
  tasklist | grep -qi "acs.exe" && { echo "game runs" > $V/q1.done; exit 1; }
  bash run_heavy.sh ovl_$r $P $V/ovl.py out_merged/ajka_bakony_v100/${r}_scenery.kn5 $V/ovl_$r.txt > $V/ovl_$r.log 2>&1
done
date > $V/q1.done
for r in "cache_ajka ajka_devecser" "cache_ajka_ext ajka_ext" "cache_bakony2 bakony_region" "cache_papa papa_region"; do set -- $r
  bash run_heavy.sh med_$2 $P $V/medcheck.py $1 out_merged/ajka_bakony_v100/$2_scenery.kn5 $V/med_$2.txt > $V/med_$2.log 2>&1
done
date > $V/q1b.done
