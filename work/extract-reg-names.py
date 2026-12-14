import re

with open(r'C:\elish-pc\data\xe\elish-gpu\work\qcdxkm8250.c', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

matches = re.findall(r'FUN_14026e3d0\([^,]+,[^,]+,\"([^\"]+)\"', text)
unique = sorted(set(matches))
print('Count:', len(unique))
for u in unique:
    print(u)
