from PIL import Image
import numpy as np

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\key_c.png").convert("L")
arr = np.array(im)
# Find rows with text
row_sums = np.sum(arr > 100, axis=1)
for y in range(len(row_sums)):
    if row_sums[y] > 0:
        # print row index and count of non-zero pixels
        line = "".join("#" if arr[y, x] > 180 else ("." if arr[y, x] > 80 else " ") for x in range(100, 200))
        print(f"y={y:3d} (sum={row_sums[y]:3d}): {line[:60]}")
