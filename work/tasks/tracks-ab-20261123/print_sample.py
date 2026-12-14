from PIL import Image
import numpy as np

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\key_sample.png").convert("L")
arr = np.array(im)
for y in range(0, arr.shape[0], 3):
    line = "".join("#" if arr[y, x] > 180 else ("." if arr[y, x] > 90 else " ") for x in range(0, arr.shape[1], 2))
    if any(c != " " for c in line):
        print(f"{y:3d}: {line}")
