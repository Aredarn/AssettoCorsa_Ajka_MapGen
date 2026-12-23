import sys,re; sys.path[:0]=['.']; import seam_fit as SF, seam_fill as SL
W='out_merged/ajka_bakony_v103/papa_region_scenery.kn5'; own={q[0] for q in SF.kn5_meshes('out_papa/ac_track/papa_region_scenery.kn5')}; n=[(q[0],q[1]) for q in SF.kn5_meshes(W)]
rim=[q for q in n if q[0] not in own]; print(len(own),len(n),'rim',len(rim),rim[:3],'ground',sum(SL._ground(*q) for q in rim),'far',sum(SL._far(*q) for q in rim), 'names twice',len(n)-len({q[0] for q in n}))
src=open('bridges/v102/addpatch_lm.py',encoding='utf-8').read(); i=src.index('class _Rim'); j=src.index('def _meshes'); exec(src[i:j]); a=_Rim(rim[0][0]); print(SL._ground(a,'rim_patch_elsewhere'),SL._far(a,'rim_patch_elsewhere'),a in {rim[0][0]})
