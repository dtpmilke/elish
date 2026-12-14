from PIL import Image

im = Image.open(r"C:\elish-pc\work\tasks\tracks-ab-20261123\cur_kb.png")
# Let's crop row 1 where the big Cyrillic letters are:
# In 2560x800 keyboard, row 1 letters (Й Ц У К Е Н Г Ш Щ З Х Ъ):
# let's crop y from 100 to 500, x from 100 to 2400
im.crop((100, 100, 2460, 450)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\kb_letters_r1.png")
# row 2 letters (Ф Ы В А П Р О Л Д Ж Э):
im.crop((150, 280, 2400, 600)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\kb_letters_r2.png")
# row 3 letters (Я Ч С М И Т Ь Б Ю):
im.crop((300, 450, 2250, 750)).save(r"C:\elish-pc\work\tasks\tracks-ab-20261123\kb_letters_r3.png")

print("Cropped rows 1, 2, 3")
