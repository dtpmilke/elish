from PIL import Image
import numpy as np

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\screen_kb_fixed.png")
print("Image size:", im.size)
# crop keyboard
kb = im.crop((0, 800, 2560, 1600))
kb.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\fixed_kb.png")

# crop row 1 letters
r1 = kb.crop((100, 100, 2460, 450))
r1.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\fixed_kb_r1.png")

# crop key "Ц"
key_c = r1.crop((230, 20, 410, 200))
key_c.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\fixed_key_c.png")

arr = np.array(key_c.convert("L"))
for y in range(0, arr.shape[0], 2):
    line = "".join("#" if arr[y, x] > 180 else ("." if arr[y, x] > 90 else " ") for x in range(0, arr.shape[1], 2))
    if any(c != " " for c in line):
        print(f"{y:3d}: {line}")
