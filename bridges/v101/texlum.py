from PIL import Image; import numpy as np
for n in ("grass","forest","canopy","terrain_meadow","rock"):
    try: a=np.asarray(Image.open("textures/%s_diff.png"%n).convert("RGB"),float); print(n,a.shape,a.reshape(-1,3).mean(0).round(1))
    except Exception as e: print(n,e)
