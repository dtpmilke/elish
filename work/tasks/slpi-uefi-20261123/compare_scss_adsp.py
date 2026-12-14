with open('/mnt/c/elish-pc/work/tasks/slpi-uefi-20261123/live_dsdt.aml', 'rb') as f:
    data = f.read()

# SCSS: from 0x44cfa to 0x44dd0
scss_block = data[0x44cfa:0x44dd0]
print("=== SCSS BLOCK ===")
print("Length:", len(scss_block))
print("Hex:", scss_block.hex())

# ADSP: from 0x44dd0 to 0x44ea0
adsp_block = data[0x44dd0:0x44ea0]
print("\n=== ADSP BLOCK ===")
print("Length:", len(adsp_block))
print("Hex:", adsp_block.hex())
