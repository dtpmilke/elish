from PIL import Image
import numpy as np

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\screen_user_now.png")
# Let's crop several sections:
# Top bar
im.crop((0, 0, 2560, 200)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\sec_top.png")
# Middle
im.crop((0, 400, 2560, 900)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\sec_mid.png")
# Bottom
im.crop((0, 900, 2560, 1600)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\sec_bot.png")

# Check if keyboard window is visible:
arr = np.array(im.convert("L"))
print("sec_bot min/max/mean:", arr[900:, :].min(), arr[900:, :].max(), arr[900:, :].mean())
# Let's inspect where dark / light areas are
