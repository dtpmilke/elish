import zlib

with open(r"C:\elish-pc\work\dev\wifi-uefi\backup\Mu-elish-3c130a93.img", 'rb') as f:
    data = f.read()

idx = 2048
d = zlib.decompressobj(wbits=31)
decomp = d.decompress(data[idx:])
print("Decompressed bytes:", len(decomp))
print("Unconsumed tail bytes:", len(d.unused_data))

with open(r"C:\elish-pc\work\SILICIUM_UEFI.fd-bootshim", 'wb') as out:
    out.write(decomp)

words = [b"bootaa64.efi", b"bootmgfw.efi", b"EFI\\", b"ResetSystem", b"Watchdog", b"PcieInit", b"ACPI", b"DSDT", b"FPDT", b"shell.efi", b"bootarm.efi"]
for w in words:
    cnt = decomp.lower().count(w.lower())
    print(f"'{w.decode()}' count: {cnt}")
