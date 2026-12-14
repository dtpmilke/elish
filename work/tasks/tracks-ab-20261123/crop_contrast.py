from PIL import Image

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\screen_user_now.png")
c1 = im.crop((0, 950, 2560, 1200))
c1.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\crop_1000.png")

c2 = im.crop((0, 1350, 2560, 1550))
c2.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\crop_1400.png")

# Also let's crop the whole keyboard at 950..1600
kb = im.crop((0, 950, 2560, 1600))
kb.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\kb_full.png")

print("Saved crop_1000.png, crop_1400.png, kb_full.png")
