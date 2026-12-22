# coordinator: after chain b: pictures of the finished v102 (same views as pa_o_ = v101), stage folder for a possible install (nothing goes into the game)
cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh; V=bridges/v102
until [ -f $V/chain_b.done ]; do sleep 5; done; grep -q ^OK $V/chain_b.done || { echo "chain b: $(cat $V/chain_b.done)" > $V/coord_pics.done; exit 1; }
export NOSHADOW=1 RAD=250 NOTREE=1; X=out_merged/ajka_bakony_v102_draw
for j in v102a.json v102b.json v102p.json; do game 5000; bash bridges/v101/rv.sh $j $X pf_n_; done
date > $V/coord_pics.done
