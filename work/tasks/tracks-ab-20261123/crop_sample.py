from PIL import Image

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\cur_kb.png")
# Y is between 36 and 726.
# Row 1 of letters is around Y: 220 to 360
# Let's save a crop of row 1 (letters)
im.crop((50, 200, 2510, 380)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\letters_row1.png")
# Row 2 (Ф Ы В А П Р О Л Д Ж Э) is around Y: 380 to 540
im.crop((120, 380, 2440, 540)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\letters_row2.png")
# Let's crop key 'А' / 'П' around x=800..1100, y=380..540
im.crop((800, 390, 1100, 530)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\key_sample.png")
print("Saved letters_row1.png, letters_row2.png, key_sample.png")
