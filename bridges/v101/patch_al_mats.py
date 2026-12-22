s=open("ajka_landmarks.py",encoding="utf-8").read()
old='''        "lm_timber", "lm_porch", "lm_coop", "lm_planks"]
'''
new='''        "lm_timber", "lm_porch", "lm_coop", "lm_planks"]
MATS += ["chips", "yard"]                                  # v101: the power plant's yard (plant_yard.MATS)
'''
assert s.count(old)==1; s=s.replace(old,new)
old2='''    save(noise(im, 5).filter(ImageFilter.GaussianBlur(0.6)), "lm_helipad")
'''
new2='''    save(noise(im, 5).filter(ImageFilter.GaussianBlur(0.6)), "lm_helipad")
    import plant_yard as PY_
    PY_.make_textures(tex_dir)                             # v101: det_chips, det_yard
'''
assert s.count(old2)==1; s=s.replace(old2,new2)
open("ajka_landmarks.py","w",encoding="utf-8").write(s); print("ok")
