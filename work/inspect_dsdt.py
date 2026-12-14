import os

p = r"C:\elish-pc\work\live-DSDT.aml"
with open(p, "rb") as f:
    data = f.read()

print("Live DSDT size:", len(data))
# Search for Device (SCSS)
# In AML: 0x5B 0x82 <pkg_len> 'SCSS'
idx = 0
found = []
while True:
    i = data.find(b"SCSS", idx)
    if i == -1: break
    found.append(i)
    idx = i + 4

print("Found SCSS at offsets:", [hex(x) for x in found])
for off in found:
    print(f"--- Context at {hex(off)} ---")
    sub = data[off-8:off+100]
    print(sub)
    # Check for _STA
    sta_i = sub.find(b"_STA")
    if sta_i != -1:
        print(f"Found _STA near {hex(off)}: offset within context {sta_i}")
        print("Bytes around _STA:", list(sub[sta_i:sta_i+20]))
