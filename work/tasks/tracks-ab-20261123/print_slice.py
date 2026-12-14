from PIL import Image
import numpy as np

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\crop_1000_left.png").convert("L")
arr = np.array(im)
print("crop_1000_left shape:", arr.shape)
# print lines where text appears
for y in range(0, arr.shape[0], 4):
    line = "".join("#" if arr[y, x] > 180 else ("." if arr[y, x] > 90 else " ") for x in range(0, min(arr.shape[1], 150), 2))
    if any(c != " " for c in line):
        print(f"y={y:3d}: {line}")
