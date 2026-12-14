"""Requires separate authorization. Read-only ADB on ELISH_SERIAL. No hive persisted."""
import io,os,shlex,subprocess,sys
from profile import HERE,SOURCE,inputs,Registry,profile,require,sha256,json,audit,maps
from platform_check import POLICY

def read():
    adb=[str(__import__("pathlib").Path(os.environ["LOCALAPPDATA"])/"Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe"),"-s","ELISH_SERIAL"]
    for k,v in [("ro.serialno",b"ELISH_SERIAL"),("ro.product.device",b"elish"),("sys.boot_completed",b"1")]:
        require(subprocess.check_output(adb+["shell","getprop",k],timeout=10).strip()==v,"identity "+k)
    script=r'''
set -eu
d=/dev/block/by-name/win
test "$(readlink -f "$d")" = /dev/block/sda36
grep -q '^tmpfs /dev tmpfs ' /proc/mounts
if grep -qE '^/dev/block/(sda36|by-name/win) ' /proc/mounts; then exit 2; fi
m=$(mktemp -d /dev/elish-pil.XXXXXX)
if ! /system_ext/bin/mount.ntfs -o ro,norecover "$d" "$m"; then rmdir "$m"; exit 1; fi
trap 'umount "$m" && rmdir "$m"' EXIT
grep -q " $m fuseblk ro," /proc/mounts
w="$m/Windows/System32"
r="$w/DriverStore/FileRepository"
f="$w/config/SYSTEM"
test -f "$f"
size=$(stat -c %s "$f")
test "$size" -gt 4096
test "$size" -le 134217728
printf '%016x' "$size"
for file in "$f" "$r/qcpep.wd8250.inf_arm64_5946bbfc6d49db89/qcpep8250.sys" "$r/qcpil8250.inf_arm64_7ee37a578d6de1fb/qcpil8250.sys" "$r/qcdx8250.inf_arm64_a5505ccbf9897acf/qcdxkm8250.sys"; do
    test -f "$file"
    sha256sum "$file" | cut -c 1-64 | tr -d '\n'
done
cat "$f"
for log in "$f.LOG1" "$f.LOG2"; do
    size=$(stat -c %s "$log")
    test "$size" -le 67108864
    printf '%016x' "$size"
    sha256sum "$log" | cut -c 1-64 | tr -d '\n'
    cat "$log"
done
umount "$m"
trap - EXIT
rmdir "$m"
if grep -q " $m " /proc/mounts; then exit 3; fi
printf UNMOUNTED
'''
    buf=subprocess.check_output(adb+["exec-out","su -c "+shlex.quote(script)])
    require(buf.endswith(b"UNMOUNTED"),"unmount not confirmed")
    print("ELISH_SERIAL elish /dev/block/sda36 ro,norecover UNMOUNTED")
    end=272+int(buf[:16],16)
    data=buf[272:end]
    require(len(data)==int(buf[:16],16) and data[:4]==b"regf","invalid transfer")
    pins={k:buf[16+i*64:80+i*64].decode() for i,k in enumerate(["SYSTEM","qcpep","qcPILC","QCDX"])}
    require(sha256(data).hexdigest()==pins["SYSTEM"],"SYSTEM transfer changed")
    print("SYSTEM bytes",len(data),"seq",data[4:8].hex(),data[8:12].hex(),pins)
    from Registry.RegistryLog import RegistryLog
    stream=io.BytesIO(data)
    raw=profile(io.BytesIO(data))
    print("Raw SYSTEM PIL matches December 8",raw==profile(SOURCE))
    gap=0
    logs=[]
    for name in ("LOG1","LOG2"):
        n=int(buf[end:end+16],16)
        content=buf[end+80:end+80+n]
        require(sha256(content).hexdigest()==buf[end+16:end+80].decode(),name)
        end+=80+n
        pins[name]=sha256(content).hexdigest()
        if content[:4]==b"regf":
            stream.seek(0)
            log=RegistryLog(stream,io.BytesIO(content))
            print(name,n,log.first_log_sequence(),log.is_eligible_log())
            if log.is_eligible_log():
                logs.append(log)
    require(end==len(buf)-9,"framing")
    if data[4:8]!=data[8:12]:
        require(logs,"no eligible SYSTEM journal")
        logs.sort(key=lambda item:item.first_log_sequence())
        gap=logs[0].first_log_sequence()-int.from_bytes(data[8:12],"little")
        print("Journal start minus base secondary",gap,"provisional if nonzero")
        seq=logs[0].recover_hive()
        require(seq is not None,"empty log")
        if len(logs)>1:
            seq=logs[1].recover_hive_continue(seq+1)
        data=stream.getvalue()
        require(seq is not None and data[4:8]==data[8:12] and int.from_bytes(data[4:8],"little")==seq,"incomplete recovery")
        print("In memory only, recovered through sequence",seq)
        pins["recovered"]=sha256(data).hexdigest()
    return data,pins,raw,gap

if __name__=="__main__":
    require(sys.argv[1:]==["--authorized-ELISH_SERIAL"],"explicit approval required")
    before,_,donor=inputs()
    data,pins,raw,gap=read()
    live=Registry.Registry(io.BytesIO(data))
    old=Registry.Registry(str(SOURCE))
    def params(h):
        return {v.name():v.value() for v in h.open(POLICY).values() if v.value_type()==4}
    def driver(h,name):
        return h.open("ControlSet001\\Services\\"+name).value("ImagePath").value().lower()
    actual=profile(io.BytesIO(data))
    same=actual==before
    settings=params(live)==params(old)
    paths=all(driver(live,x)==driver(old,x) for x in ("qcpep","qcPILC","QCDX"))
    print("December 8 equality PIL",same,"qcpep DWORDs",settings,"paths",paths)
    evidence=dict(sha256=pins,pil=actual,journal_delta=gap,raw_same=raw==actual,comparison=dict(pil=same,policy=settings,paths=paths),
                  ranges=audit(actual,maps()),deploy=False)
    (HERE/"current-check.json").write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf8")
    require(same and settings and paths,"current mismatch")
    require(pins["qcpep"]=="167ca99636e9a955d2249e423009c1787026bdb756ebd1bd289ea3041a06d648" and
            pins["qcPILC"]=="6150bc12988be9b40786d46bddfcde01d7a0d105487b562bdf6f6e15668a6cb4" and
            pins["QCDX"]=="30d72e11dc727bf30cd55786f6908720338bcea988383e924cee0f9b446f26b6","driver mismatch")
    require(raw==actual,"PIL changed during replay")
    print("Raw and replayed PIL match. Three driver hashes verified. Journal continuity to base:",gap==0)
