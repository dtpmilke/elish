from hashlib import sha1, sha256
from pathlib import Path


SOURCE = Path.home() / "Downloads" / (
    "Need for Speed - Underground (USA) (En,Fr,De,Es,It,Nl,Sv,Zh,Ko)"
)
TASK = Path(__file__).resolve().parent
RAW = 2352
BATCH = RAW * 1024
EXPECTED = (
    "0ee9e6b91ac0f7d30a1ceee823272f63b5f3894c",
    "a8627bf78f2824a1ee9dea29830c8d465e04b0ab",
)


for disc, expected in enumerate(EXPECTED, 1):
    [image] = (SOURCE / f"Disc {disc}").glob("*.bin")
    iso = TASK / f"nfsu-disc{disc}-install.iso"
    source_hash = sha1()
    iso_hash = sha256()
    with image.open("rb") as source, iso.open("xb") as output:
        while block := source.read(BATCH):
            if len(block) % RAW:
                raise ValueError(f"Incomplete raw sector in {image.name}")
            source_hash.update(block)
            payload = b"".join(block[i + 16:i + 2064] for i in range(0, len(block), RAW))
            output.write(payload)
            iso_hash.update(payload)
    if source_hash.hexdigest() != expected:
        raise ValueError(f"Source SHA-1 mismatch for disc {disc}; do not use {iso.name}")
    with iso.open("rb") as built:
        built.seek(16 * 2048)
        header = built.read(72)
    if header[:6] != b"\x01CD001" or header[40:72].strip() != f"NFSUDISK{disc}".encode():
        raise ValueError(f"Unexpected filesystem for disc {disc}; do not use {iso.name}")
    print(f"{iso.name} {iso.stat().st_size} SHA256={iso_hash.hexdigest()}", flush=True)
