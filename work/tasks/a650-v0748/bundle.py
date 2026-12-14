"""Run after the documented build from work/tasks/a650-v0748."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parent
files = [root / name for name in (
    'hfi-layout.log',
    'tests/check-filter.py','lifetime.log','cycle1.log','cycle2.log',
    'RESULT.md', 'run48.ps1','mmu1.log', 'trace.py', 'callers.py', 'refs39.py','tree39.py','verify38.py','verify39.py','verified39.log','verify40.py','verified40.log','verify41.py','verified41.log','kinds42.py','verify42.py','verified42.log', 'SPEC.md', 'verify-pep.py', 'pep-evidence.log', 'build-offline.ps1', 'bundle.py', 'verified.log',
    'verify-topology.py', 'topology.log', 'providers.py', 'providers.log', 'verified.map')]
for folder in ('src', 'tests', 'firmware', 'render-only-arm64'):
    files.extend(p for p in (root / folder).iterdir() if p.is_file() and
                 p.suffix in {'.h', '.c', '.ps1', '.cmd', '.qcom', '.txt', '.inf', '.fw'})
files.extend((root / 'render-only-arm64/package').glob('*'))
files.extend([root.parent / 'gpu0-trial-20261213/end-to-end/pep-ddr-owner/elish-icb-topology.json',
              root.parents[1] / 'dev/d6-gpu/a650_gmu.bin',
              root.parents[1] / 'runs/fwt4b-post-20261118-hfi-q118.bin',
              root.parents[1] / 'runs/fwt4b-post-20261118-hfi-qdata.bin'])
files.extend([root / 'reference.py', root / 'reference.log', root / 'tests/board-reference.bin',
              root / 'render-only-arm64/out/ElishPlatformOwner.lib', root / 'APSS.md',
              root / 'apss-check/verified.log'])
files.extend(root.parent / 'a650-pep-ddr30' / name for name in ('trace.py','verify.py','verified.log'))
files.extend(root.parent / 'a650-provider-study' / name for name in ('trace.py','check-flow.py','flow.log','icache.py','icache.log'))
files.append(root.parent / 'gpu0-trial-20261213/end-to-end/gmu-owner/verify.py')
files.extend(root / 'render-only-arm64/out' / name for name in ('ElishGpu0Lower.sys','ElishGpu0Lower.map'))
archive = root / 'ElishA650Render-0.7.48-offline.zip'
hashes = {}
with ZipFile(archive, 'w', compression=ZIP_DEFLATED) as z:
    for path in sorted(files):
        name = path.relative_to(root.parents[2]).as_posix()
        data = path.read_bytes()
        hashes[name] = sha256(data).hexdigest()
        z.writestr(name, data)
    manifest = ''.join(f'{digest}  {name}\n' for name, digest in hashes.items())
    z.writestr('SHA256SUMS.txt', manifest)
with ZipFile(archive) as z:
    assert len(z.namelist()) == len(files) + 1
    assert z.read('SHA256SUMS.txt') == manifest.encode()
    for name, digest in hashes.items():
        assert sha256(z.read(name)).hexdigest() == digest, name
print('Verified', len(hashes), 'files. SHA256', sha256(archive.read_bytes()).hexdigest())






















