import sys
import re

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

# Search for UBWC in ascii and utf-16
print("Searching ASCII...")
for m in re.finditer(b"UBWC[a-zA-Z0-9_]*", data):
    print("Found ASCII:", m.group(0).decode("ascii"))

print("Searching UTF-16...")
for m in re.finditer(b"U\x00B\x00W\x00C\x00[a-zA-Z0-9_\x00]*", data):
    try:
        s = m.group(0).decode("utf-16le")
        print("Found UTF-16:", s)
    except:
        pass
