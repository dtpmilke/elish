from PIL import Image
import numpy as np

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\screen_user_now.png").convert("L")
arr = np.array(im)

# Let's find horizontal gradient / contrast
diff_y = np.abs(arr[1:, :] - arr[:-1, :])
# find blocks with high contrast
block_h = 40
block_w = 40
high_contrast_blocks = []
for y in range(0, arr.shape[0] - block_h, block_h):
    for x in range(0, arr.shape[1] - block_w, block_w):
        val = np.mean(diff_y[y:y+block_h, x:x+block_w])
        if val > 15:
            high_contrast_blocks.append((y, x, val))

print(f"Found {len(high_contrast_blocks)} high contrast blocks.")
# group by y range
y_counts = {}
for y, x, val in high_contrast_blocks:
    bucket = (y // 100) * 100
    y_counts[bucket] = y_counts.get(bucket, 0) + 1

for b in sorted(y_counts.keys()):
    print(f"Y={b}..{b+100}: {y_counts[b]} blocks")
