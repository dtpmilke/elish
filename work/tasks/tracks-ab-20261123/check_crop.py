from PIL import Image

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\keyboard_crop.png")
print("size:", im.size)
# The image is 1144x218. Let's inspect the RGB channels and variance
# Let's see what keys are on this crop
im.resize((im.width // 2, im.height // 2)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\keyboard_crop_small.png")
