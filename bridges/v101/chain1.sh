cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; V=bridges/v101
until grep -q "near cells\|Traceback" $V/cover.log 2>/dev/null; do sleep 60; done
bash $V/q1.sh; bash $V/q2.sh; date > $V/chain1.done
