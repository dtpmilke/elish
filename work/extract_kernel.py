with open(r"C:\elish-pc\work\dev\wifi-uefi\backup\Mu-elish-3c130a93.img", 'rb') as f:
    f.seek(2048)
    kernel = f.read(1994339)

with open(r"C:\elish-pc\work\uefi_kernel.bin", 'wb') as f:
    f.write(kernel)

print("Kernel size:", len(kernel))
print("Kernel header:", kernel[:64].hex())
# Check strings inside UEFI kernel
words = [b"bootaa64.efi", b"bootmgfw.efi", b"EFI\\", b"ResetSystem", b"Watchdog", b"PcieInit", b"ACPI", b"DSDT", b"FPDT"]
for w in words:
    pos = 0
    cnt = 0
    while True:
        idx = kernel.lower().find(w.lower(), pos)
        if idx == -1:
            break
        cnt += 1
        pos = idx + len(w)
    print(f"'{w.decode()}' count: {cnt}")
