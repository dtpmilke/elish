with open(r"C:\elish-pc\work\dev\wifi-uefi\backup\Mu-elish-3c130a93.img", 'rb') as f:
    data = f.read()

idx = data.find(b'\x1f\x8b\x08')
print("Found gzip at offset:", idx)
if idx != -1:
    import gzip
    decomp = gzip.decompress(data[idx:])
    print("Decompressed size:", len(decomp))
    with open(r"C:\elish-pc\work\SILICIUM_UEFI.fd-bootshim", 'wb') as out:
        out.write(decomp)
    
    words = [b"bootaa64.efi", b"bootmgfw.efi", b"EFI\\", b"ResetSystem", b"Watchdog", b"PcieInit", b"ACPI", b"DSDT", b"FPDT"]
    for w in words:
        cnt = decomp.lower().count(w.lower())
        print(f"'{w.decode()}' count: {cnt}")
