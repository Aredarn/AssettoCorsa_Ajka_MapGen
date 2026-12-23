cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh; P="../5.3/python/bin/python.exe -X utf8 -W ignore"; V=bridges/v103; K=out_boxtest/vc_varoslod2/ac_track/ajka_devecser_scenery.kn5
until [ -f $V/q3.done ]; do sleep 15; done
game 6000; bash bridges/v101/boxm.sh ajka vc_varoslod2 "10900,4300,13200,5500" > $V/vc_varoslod2.txt 2>&1
$P $V/r8cmp.py $K $V/r8_box2.png < /dev/null > $V/box2_num.txt 2>&1; $P $V/bank.py $K "10950,4350,13150,5450" < /dev/null >> $V/box2_num.txt 2>&1; $P $V/side.py ajka $K out_merged/ajka_bakony_v102/ajka_devecser_scenery.kn5 "10950,4350,13150,5450" < /dev/null >> $V/box2_num.txt 2>&1
$P $V/built.py $V/built_b2.npz $K out_boxtest/vc_arena/ac_track/veszprem_region_scenery.kn5 out_boxtest/vc_skanyar/ac_track/papa_region_scenery.kn5 < /dev/null >> $V/box2_num.txt 2>&1; $P $V/bcount.py $V/built_b2.npz < /dev/null >> $V/box2_num.txt 2>&1
game 5000; NOSHADOW=1 RAD=250 NOTREE=1 bash bridges/v101/rv.sh v103a.json out_boxtest/vc_varoslod2/ac_track vc2_ > $V/rv7.log 2>&1; date > $V/q4.done
