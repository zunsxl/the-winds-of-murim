"""Read delivered terrain into mesh samples for the non-shipping scene proof."""
from pathlib import Path
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent;ART=HERE.parents[3]/'ArtSource/v0.1.0/Landform'
x=np.arange(-900,901,4,dtype=float);y=np.arange(-700,701,4,dtype=float)
xx,yy=np.meshgrid(x,y);rows=np.rint((4032-yy)/2).astype(int);cols=np.rint((xx+4032)/2).astype(int)
h=(np.asarray(Image.open(ART/'T_HomeValley_Height.png'),dtype=float)-32768)/128+100
f=np.asarray(Image.open(ART/'T_HomeValley_Layer_ForestFloor.png'))/255
t=np.asarray(Image.open(ART/'T_HomeValley_Layer_Turf.png'))/255
w=np.asarray(Image.open(ART/'T_HomeValley_Water.png'))/255
np.savez_compressed(HERE/'fidelity-candidates/scene-samples.npz',x=x,y=y,z=h[rows,cols],forest=f[rows,cols],turf=t[rows,cols],water=w[rows,cols])
