from PIL import Image
import numpy as np

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\cur_kb.png").convert("L")
arr = np.array(im)
print("cur_kb min/max/mean:", arr.min(), arr.max(), arr.mean())
# find y range where pixels > 150
y_indices = np.where(np.any(arr > 150, axis=1))[0]
if len(y_indices):
    print("Y range of bright pixels:", y_indices[0], "to", y_indices[-1])
x_indices = np.where(np.any(arr > 150, axis=0))[0]
if len(x_indices):
    print("X range of bright pixels:", x_indices[0], "to", x_indices[-1])
