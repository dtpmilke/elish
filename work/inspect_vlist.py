with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

# Let's inspect 0xC973F0..0xC97450
print(data[0xC973F0:0xC97450].hex())
