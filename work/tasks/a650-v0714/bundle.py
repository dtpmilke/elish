"""Package only the specified local development inputs. Never installs or signs."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
import struct
import power

here=Path(__file__).resolve().parent
root=here.parents[2]
package=here/"render-only-arm64/package"
reader=here/"resource-check"
outfile=here/"ElishA650Render-0.7.14-offline.zip"

def check(ok,why):
    if not ok:
        raise ValueError(why)

def digest(data):
    return sha256(data).hexdigest()

def arm64(path,subsystem):
    data=path.read_bytes()
    pe=struct.unpack_from("<I",data,60)[0]
    check(data[pe:pe+6]==b"PE\0\0\x64\xaa","ARM64 machine "+path.name)
    check(struct.unpack_from("<H",data,pe+24)[0]==0x20b,"PE32+")
    check(struct.unpack_from("<H",data,pe+92)[0]==subsystem,"PE subsystem")
    check(struct.unpack_from("<II",data,pe+24+112+32)==(0,0),"unexpected embedded signature")
    return data

def build():
    power.main()
    driver=arm64(package/"ElishA650Render.sys",1)
    for c in power.pmcl():
        check(power.UUID(c['guid']).bytes_le in driver and c['name'].encode()+b'\0' in driver, c['name'])
    exe=arm64(reader/"resources-arm64.exe",3)
    check(b"phase=gfx-assigned" in driver and b"phase=platform-power-and-gmu-domain" in driver,"driver markers")
    check(b"elish-observation" in exe and b"host-control" not in exe,"wrong diagnostic build")
    inf=(package/"ElishA650Render.inf").read_text(encoding="utf-8-sig")
    check("0.7.14.0" in inf and "ROOT\\ELISHA650RENDER" in inf and "ACPI\\" not in inf,"INF")
    check(inf==(here/"render-only-arm64/ElishA650Render.inf").read_text(encoding="utf-8-sig"),"inf copy")
    syms=(here/"render-only-arm64/out/ElishA650Render.map").read_text(errors="replace")
    for name in ("ElishProbeAssignedGfx","__imp_IoGetDeviceProperty ","ElishAcquireA650Port","ElishRenderInterrupt",
                 " ElishSetFState ", " BindCx ", " RetireCx ", " StartPower ", " StopPower ", " StartGmuStage "):
        check(name in syms,name)
    logs={f:(here/f).read_text(encoding="utf-8-sig") for f in ("round3.log","panel.log","pair.log")}
    for token in ("restored all 12 observed F-states","WDDM 12 power descriptors, 20 invalid profiles", "6 CX F-state transitions", "3 ambiguous completions quarantined without retry",
                  "retired CX rejects stale provider", "offline-package arm64: PASS","offline-test: PASS","4097 IBs","7 GX losses","WDDM loses GX","all-ones IRQ",
                  "GMU sync=STATUS_TIMEOUT result=c00000b5 reset=1 owners=0 HFI=0",
                  "WDDM power 12 acquire failures and 3 partial rollback retries","CX WDDM 9 invalid bindings, 3 balanced Active/Idle pairs","GMU 12 map, 3 sync, 12 unmap","WDDM -> Windows GMU adapter","GMU rejects 7 overlapping"):
        check(token in logs["round3.log"],token)
    check(logs["panel.log"].count("PASS: 128 frames")==2 and "33 invalid" in logs["pair.log"]
          and "12 components, 27 F-states" in logs["pair.log"],"tests")
    files=[here/x for x in ["RESULT.md","SPEC.md","build-offline.ps1","bundle.py","panel.log","pair.log","round3.log",
             "render-only-arm64/out/ElishA650Render.map","tests/test_wddm_render.exe",
             "resource-check/capture.c","resource-check/build.ps1","resource-check/check.py","resource-check/resources-arm64.exe",
             "firmware/check.cmd","firmware/test_firmware.c"]]
    files.extend(here/x for x in ['power.py','events.py','test_power.py','pmcl.json','power.log'])
    files.extend(here/(n+'.json') for n in power.traces)
    files.append(here.parent/'gpu-nfsu-plan-20261125/read-etl-events-20261204.py')
    for sub in ("src","tests","render-only-arm64"):
        files.extend(p for p in (here/sub).iterdir() if p.is_file() and
                     p.suffix in (".c",".h",".ps1",".fw",".inf",".txt",".qcom"))
    files.extend(package/x for x in ("ElishA650Render.sys","ElishA650Render.inf","elisha650render.cat",
                                   "a650_gmu.bin","a650_sqe.fw","NOTICE.txt","LICENSE.qcom"))
    files.extend(root/x for x in ("work/dev/d6-gpu/a650_gmu.bin","work/runs/fwt4b-post-20261118-hfi-qdata.bin",
        "work/tasks/clean-install-20261206/gpu-ssh/live-SSD3.aml","work/tasks/clean-install-20261206/gpu-ssh/live-SSD3.dsl",
        "work/tasks/a650-v06/gpu-resources.log"))
    entries={}
    for p in files:
        name=p.relative_to(root).as_posix()
        check(p.resolve()==p and name not in entries,name)
        entries[name]=p.read_bytes()
    manifest="".join(f"{digest(entries[n])}  {n}\n" for n in sorted(entries))
    (here/"SHA256SUMS.txt").write_bytes(manifest.encode())
    entries["SHA256SUMS.txt"]=manifest.encode()
    entries["README.txt"]=("PC-only development archive. Unsigned. Do not install.\r\n"
        "Start with work/tasks/a650-v0714/RESULT.md. Extract to a new empty folder.\r\n").encode()
    with ZipFile(outfile,"w",compression=ZIP_DEFLATED) as z:
        for name in sorted(entries):
            z.writestr(name,entries[name])
    with ZipFile(outfile) as z:
        check(z.testzip() is None and len(z.namelist())==len(entries),"zip")
        for name,data in entries.items():
            check(z.read(name)==data,name)
    print("PASS all",len(entries),"archive entries, ARM64 driver and ARM64 reader verified")
    print("SYS",digest(driver))
    print("EXE",digest(exe))
    print("ZIP",digest(outfile.read_bytes()))

if __name__=="__main__":
    build()
