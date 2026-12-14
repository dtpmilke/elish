from PIL import Image

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\crop_1000.png")
# Let's crop smaller pieces: left, middle, right
w = im.width
im.crop((0, 0, 800, im.height)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\crop_1000_left.png")
im.crop((800, 0, 1600, im.height)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\crop_1000_mid.png")
im.crop((1600, 0, 2400, im.height)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\crop_1000_right.png")

# Also in crop_1400:
im2 = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\crop_1400.png")
im2.crop((0, 0, 800, im2.height)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\crop_1400_left.png")
im2.crop((800, 0, 1600, im2.height)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\crop_1400_mid.png")
im2.crop((1600, 0, 2400, im2.height)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\crop_1400_right.png")

print("Saved left, mid, right crops")
