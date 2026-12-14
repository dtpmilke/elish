from hashlib import sha256
from pathlib import Path
from struct import unpack_from


ROOT = Path(__file__).resolve().parents[4]
CAPTURE = ROOT / "work/runs/fwt4b-post-20261118-hfi-qdata.bin"
PACKAGE = ROOT / "work/tasks/a650-v07/render-only-arm64/package"
FWT = ROOT / "work/tasks/gmu-fwt1-20261117"


def show_firmware(path):
    data = path.read_bytes()
    offset = 0
    while offset < len(data):
        address, length, *_ = unpack_from("<4I", data, offset)
        if length and address <= 0x10007FE0 and 0x10007FF4 <= address + length:
            versions = unpack_from("<5I", data, offset + 16 + 0x10007FE0 - address)
            assert versions[-1] == 0x20000001
            print(path.relative_to(ROOT), sha256(data).hexdigest(), "versions", *(f"{v:08x}" for v in versions))
            return
        offset += 16 + length
    raise ValueError(f"No DTCM version payload in {path}")


data = CAPTURE.read_bytes()
assert sha256(data).hexdigest() == "d24a45f3e86f78b2635ff6ab99c151c373fbc2143088b0d3e0daa23a0802e6e6"
q0_start = unpack_from("<2I", data, 0xC4 * 4)
q1_start_ack = unpack_from("<4I", data, 0x1000 + 0xBC * 4)
q1_other_ack = unpack_from("<4I", data, 0x1000 + 0xD0 * 4)
assert q0_start == (0x1300020A, 0)
assert q1_start_ack == (0x0041030A, q0_start[0], 0, 0)
assert q1_other_ack == (0x0091031E, 0x1350041E, 0, 0)
print("FWT4B Q0[0xc4]", *(f"{v:08x}" for v in q0_start))
print("FWT4B Q1[0xbc]", *(f"{v:08x}" for v in q1_start_ack))
print("FWT4B Q1[0xd0]", *(f"{v:08x}" for v in q1_other_ack))
q1 = unpack_from("<1024I", data, 0x1000)
repeated = [i for i in range(0, len(q1), 4) if q1[i] == q1_start_ack[0] and q1[i + 1] & 0xFFFFF == 0x20A]
assert len(repeated) == 23
print(f"{len(repeated)} retained START ACKs with outer ID 10 and two-DWORD request echo")
for image in (PACKAGE / "a650_gmu.bin", FWT / "fwt4-journal/a650_gmu.bin", FWT / "fwt4-control/a650_gmu.bin"):
    show_firmware(image)

for image in (PACKAGE / "a650_sqe.fw", ROOT / "data/xe/elish-android-root/elishdump/fw/a650_sqe.fw"):
    code = image.read_bytes()
    zero, descriptor = unpack_from("<2I", code)
    assert zero == 0
    print(image.relative_to(ROOT), len(code), f"descriptor={descriptor:08x}, version={descriptor & 0xFFF:03x}")
