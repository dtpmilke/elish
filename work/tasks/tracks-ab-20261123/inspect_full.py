from PIL import Image

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\screen_full_now.png")
print("size:", im.size)
# crop keyboard area (bottom half)
# 2560x1600 -> keyboard is typically roughly y: 900 to 1600
kb = im.crop((0, 900, 2560, 1600))
kb.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\kb_area.png")
print("Saved kb_area.png")
