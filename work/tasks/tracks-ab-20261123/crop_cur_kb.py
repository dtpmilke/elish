from PIL import Image

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\cur_screen.png")
print("cur_screen size:", im.size)
# keyboard in Russian layout: crop bottom half
kb = im.crop((0, 800, 2560, 1600))
kb.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\cur_kb.png")
# also crop individual key e.g. "Й" or "Ц" or "У"
# let's save a smaller preview for html
kb.resize((kb.width // 2, kb.height // 2)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\cur_kb_preview.png")
print("Saved cur_kb.png and cur_kb_preview.png")
