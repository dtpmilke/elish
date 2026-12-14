import gzip

with open(r"C:\elish-pc\work\uefi_kernel.bin", 'rb') as f:
    decomp = gzip.decompress(f.read())

print("Decompressed size:", len(decomp))
with open(r"C:\elish-pc\work\SILICIUM_UEFI.fd-bootshim", 'wb') as f:
    f.write(decomp)

words = [b"bootaa64.efi", b"bootmgfw.efi", b"EFI\\", b"ResetSystem", b"Watchdog", b"PcieInit", b"ACPI", b"DSDT", b"FPDT"]
for w in words:
    pos = 0
    cnt = 0
    while True:
        idx = decomp.lower().find(w.lower(), pos)
        if idx == -1:
            break
        cnt += 1
        pos = idx + len(w)
    print(f"'{w.decode()}' count: {cnt}")
