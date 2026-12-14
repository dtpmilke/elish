"""Validate the archived PEP path without invoking any device method."""
from trace import b,h,cs,struct,tasks,Path,re
from hashlib import sha256
if not __debug__: raise RuntimeError("Assertions required")
d=(tasks/"clean-install-20261206/gpu-ssh/live-dsdt.dsl").read_bytes()
assert sha256(d).hexdigest()=="ed7b29fb9a4a94fcadcc03740e24f54d6f15c1da9ef7da7c2e472eb6c15fe56a"
text=d.decode("utf-8-sig")
assert re.search(r'Method \(NPUR, 1, NotSerialized\)\s*\{\s*\\_SB\.AGR0\._PUR \[One\] = Arg0\s*Notify \(\\_SB\.AGR0, 0x80\)',text)
assert re.search(r'Device \(AGR0\)\s*\{\s*Name \(_HID, "ACPI000C"',text)
root=Path("C:/Program Files (x86)/Windows Kits/10/Include")
wdf=(root/"wdf/kmdf/1.33/wdffuncenum.h").read_text(errors="replace")
headers=root/"10.0.26100.0/shared"
assert "WdfDeviceGetIoTargetTableIndex = 42," in wdf
assert "WdfIoTargetSendIoctlSynchronouslyTableIndex = 186," in wdf
acpi=(headers/"acpiioct.h").read_text(errors="replace")
assert re.search(r"ACPI_EVAL_INPUT_BUFFER_SIMPLE_INTEGER_SIGNATURE_V1\s+'IieA'",acpi)
assert re.search(r"IOCTL_ACPI_EVAL_METHOD_V1\s+CTL_CODE\(FILE_DEVICE_ACPI, 1, METHOD_BUFFERED, FILE_READ_ACCESS \| FILE_WRITE_ACCESS\)",acpi)
assert re.search(r"FILE_DEVICE_ACPI\s+0x00000032",(headers/"devioctl.h").read_text(errors="replace"))
assert struct.unpack_from("<4s4sI",b,0xc7a64)==(b"AeiI",b"NPUR",(0x32<<16)|(3<<14)|4)
def check(a,expected):
    i=next(cs.disasm(b[a:a+4],a))
    assert i.mnemonic+" "+i.op_str==expected,(hex(a),i.mnemonic,i.op_str)
for a,v in {
0x21bc6c:"add x8, x8, #0x9e0",0xc6e38:"bl #0xc72d8",0xc7644:"mov w2, #0xc",
0xc767c:"bl #0x391b0",0x391c4:"add x8, x8, #0x150",0xc7694:"ldr w2, #0xc7a6c",
0xc76a0:"bl #0x44d8",0x4504:"add x8, x8, #0x5d0",0xc76b4:"b.ge #0xc790c",
0xa5c20:"bl #0x103098",0xa5c44:"add x9, x8, #0x48",0xa5c60:"b.ne #0xa5da0",
0x99224:"cmp w8, #4",0x99228:"b.eq #0x99310",0x9933c:"b.ne #0x99360",
0x99348:"b.ne #0x99360",0x99358:"bl #0x103610",0x99374:"bl #0x12f178",
0x12f1b8:"bl #0x103470",0x12f1c0:"ldr w0, [x8, #0xe70]",0x99378:"mov w3, #2",
0x99384:"ldr x0, [sp, #0x30]",0x99388:"bl #0xa4aa0"}.items():check(a,v)
assert b[0x154618:0x154625]==b"/icb/arbiter\0"
print("qcpep",h,"DSDT",sha256(d).hexdigest())
print("PASS ecbe47a8 path -> WDF 42/186 -> ACPI NPUR -> AGR0._PUR[1] and Notify(0x80)")
print("PASS BUSARB type 4 nonzero -> vector, zero -> release path, returned W0 replaced before next call")
print("Static observations only. No hardware DDR completion demonstrated.")
