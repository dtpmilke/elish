from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
files = [Path(x) for x in "nvtbb.c recovery.h fwz.h stubs.c test.c verify.ps1 build.ps1 SPEC.md RESULT.md build.log round1.log test_d0.py check_pe.py sign.sh sign.log auth-pair.log pe.log pack.py out-20261213-132414/nvtbb-recovery.unsigned.sys".split()]
archive = Path("Novatek-NT36523-D0-source.zip")
hashes = {p.as_posix(): sha256(p.read_bytes()).hexdigest() for p in files}
with ZipFile(archive, "w", compression=ZIP_DEFLATED) as z:
    for p in files:
        z.write(p)
    z.writestr("SHA256SUMS.txt", "".join(f"{h}  {k}\n" for k,h in hashes.items()))
with ZipFile(archive) as z:
    assert z.testzip() is None
    assert all(sha256(z.read(k)).hexdigest() == h for k,h in hashes.items())
print("Verified",len(files),"files. SHA256",sha256(archive.read_bytes()).hexdigest())

