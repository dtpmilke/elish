# -*- coding: utf-8 -*-
# startcmp.py <ref.png> <frame.png>... — сравнение вырезок «Пуска» (E1dc, экран 2560x1600, масштаб 200 %) с эталонным кадром.
# Для каждого кадра и каждой вырезки: число пикселей, где хоть один канал отличается от эталона больше чем на 24.
# Плюс картинка-сводка вырезок кадра (x2) рядом с файлом: <frame>-crops.png — для осмотра глазами. Только чтение кадров, запись сводок.
import sys
from PIL import Image, ImageChops
BOX = {'zakr': (755, 243, 934, 282), 'all': (1683, 238, 1790, 282), 'pins': (710, 405, 1262, 445),
       'rec': (755, 883, 954, 922), 'user': (762, 1380, 910, 1448), 'power': (1745, 1388, 1800, 1442), 'weather': (26, 1517, 211, 1587)}
def diff(a, b):
    d = ImageChops.difference(a, b).convert('RGB')
    return sum(1 for p in d.getdata() if max(p) > 24)
ref = Image.open(sys.argv[1]).convert('RGB')
print('ref', sys.argv[1], ref.size)
for f in sys.argv[2:]:
    im = Image.open(f).convert('RGB')
    if im.size != ref.size:
        print(f, 'SIZE', im.size); continue
    row = []
    crops = []
    for k, b in BOX.items():
        row.append('%s=%d' % (k, diff(ref.crop(b), im.crop(b))))
        crops.append(im.crop(b))
    W = max(c.size[0] for c in crops) * 2; Hh = sum(c.size[1] * 2 + 6 for c in crops)
    sheet = Image.new('RGB', (W, Hh), (255, 0, 255)); y = 0
    for c in crops:
        c2 = c.resize((c.size[0] * 2, c.size[1] * 2), Image.NEAREST); sheet.paste(c2, (0, y)); y += c2.size[1] + 6
    sheet.save(f.rsplit('.', 1)[0] + '-crops.png')
    print(f, ' '.join(row))
