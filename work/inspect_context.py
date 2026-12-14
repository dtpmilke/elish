with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

idx = 0x24C9B4
print("Context around 0x24C9B4:")
print(data[idx-0x80 : idx+0x80].decode('latin1', 'ignore'))
