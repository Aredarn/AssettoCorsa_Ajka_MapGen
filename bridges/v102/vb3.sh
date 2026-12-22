cd /g/SteamLibrary/steamapps/common/Blender/bakony_ac; . bridges/v101/wait_game.sh; rm -f bridges/v102/vb3.done
while [ ! -s bridges/v102/run_va2.txt ] || ! grep -q "done 'box_va2'" bridges/v100b/box_va2.log; do sleep 5; done
game 4000
bash bridges/v101/boxm.sh veszprem va3 "29950,-950,30550,-200;27400,250,28150,1000;32250,-2350,32450,-2050;33250,0,33600,300;32350,-350,32950,-50;30350,50,30480,130;31000,-2000,31300,-1750" > bridges/v102/run_va3.txt 2>&1
date > bridges/v102/vb3.done
chk skinstat 7000 bridges/v102/groundskin.py out_merged/ajka_bakony_v101 bridges/v102/skin_test.kn5 --stat > bridges/v102/skin_stat.txt 2>&1
date > bridges/v102/skin_stat.done
