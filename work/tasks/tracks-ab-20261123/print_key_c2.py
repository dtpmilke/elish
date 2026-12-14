from PIL import Image
import numpy as np

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\kb_letters_r1.png")
# Let's crop the key "Й" and "Ц"
key_j = im.crop((50, 20, 230, 200))
key_j.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\key_j.png")
key_c = im.crop((230, 20, 410, 200))
key_c.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\key_c2.png")

arr = np.array(key_c.convert("L"))
for y in range(0, arr.shape[0], 4):
    line = "".join("#" if arr[y, x] > 180 else ("." if arr[y, x] > 90 else " ") for x in range(0, arr.shape[1], 2))
    if any(c != " " for c in line):
        print(f"{y:3d}: {line}")
