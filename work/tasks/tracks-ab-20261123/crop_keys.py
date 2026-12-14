from PIL import Image

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\cur_kb.png")
# The keyboard is 2560x800.
# The keys row 1 (й ц у к е н г ш щ з х ъ) is usually around y = 200..400
# Let's crop a strip across the top letter row
row1 = im.crop((100, 200, 2460, 420))
row1.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\kb_row1.png")
# Let's crop one single key (e.g. Ц or У)
key_u = im.crop((400, 220, 560, 380))
key_u.save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\key_u.png")
print("Saved kb_row1.png and key_u.png")
