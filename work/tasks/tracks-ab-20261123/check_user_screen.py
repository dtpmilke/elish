from PIL import Image

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\screen_user_now.png")
print("User screen size:", im.size)
# Resize to fit 728 width for html_preview
preview_w = 728
preview_h = int(im.height * (preview_w / im.width))
im.resize((preview_w, preview_h)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\screen_user_now_preview.png")

# Also crop keyboard area
kb = im.crop((0, int(im.height * 0.45), im.width, im.height))
kb.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\kb_user_now.png")
print("Saved preview and kb")
