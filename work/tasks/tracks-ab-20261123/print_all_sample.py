from PIL import Image
import numpy as np

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\key_sample.png").convert("L")
arr = np.array(im)
for y in range(0, arr.shape[0], 2):
    line = "".join("#" if arr[y, x] > 180 else ("." if arr[y, x] > 80 else " ") for x in range(0, arr.shape[1], 2))
    print(f"{y:3d}: {line}")
