"""Compare SEC, DXE executables, raw ACPI tables and board-map copies in two boot images."""
from pathlib import Path
import hashlib
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"a650-v07"/"uefi-power"))
import check

EXPECTED_B635 = "b635aaca79b5c25d79bf10758851a70a8eb2db7f74bc019fd1e0731e71d3fec2"


def payloads(image, tag, ffs_name=None):
    return [(name, image[a:b]) for name,_,_,_,parts in check.sections(image)
            if ffs_name is None or name==ffs_name for t,a,b in parts if t==tag]


old_outer, old_inner = check.images()
check.IMAGE = check.IMAGE.with_name("Mu-elish-dcvs1-pep12c-soid3-bdfsid.img")
check.SHA256 = EXPECTED_B635
new_outer, new_inner = check.images()
assert payloads(old_outer,18) == payloads(new_outer,18)
for left,right in ((old_outer,new_outer),(old_inner,new_inner)):
    assert list(check.maps(left)) == list(check.maps(right))
left = payloads(old_inner,25,"AcpiTables")
right = payloads(new_inner,25,"AcpiTables")
assert len(left)==14 and left==right
for _,aml in left:
    if aml[:4]==b"DSDT" or aml[16:23]==b"ELSHGPU":
        print(aml[:4].decode(),aml[16:24].decode().strip("\x00 "),
              len(aml),hashlib.sha256(aml).hexdigest())
original, second = dict(payloads(old_inner,16)),dict(payloads(new_inner,16))
assert len(original)==len(second)==95 and original.keys()==second.keys()
diff = sorted(k for k in original if original[k]!=second[k])
assert diff==["PcieInitDxe","SmBiosTableDxe"]
print("Identical SEC TE, 3 descriptor arrays and all 14 ACPI raw sections.")
print("Changed PE32+ payloads out of 95:",", ".join(diff))
print("HWIO DXE diagnostic present:",b"physical address 0x%08x, virtual address 0x%08x"
      in original["HWIODxeDriver"])
