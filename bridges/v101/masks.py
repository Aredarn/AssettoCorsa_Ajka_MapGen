import numpy as np,glob,sys
from PIL import Image
for f in sorted(glob.glob("cache_v100/ground_*.npz")):
    z=np.load(f); m=z["mask"]; print(f,m.shape,float(z["x0"]),float(z["y0"]),float(z["cell"]),int(m.sum()),"z" in z.files)
