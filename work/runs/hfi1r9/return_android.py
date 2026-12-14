"""Complete both orderly Windows shutdowns and restore the saved P1X baseline."""
import subprocess
import sys
import time
from prepare_signed import R, T

ps=['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File']
live=R/'live'


def run(label,command,expected):
    result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=190)
    (live/(label+'.log')).write_bytes(result.stdout)
    assert result.returncode==0 and expected in result.stdout, (label,result.returncode,result.stdout[-1200:])
    print(label,result.stdout[-300:],flush=True)


def wait_ssh():
    end=time.monotonic()+240
    while time.monotonic()<end:
        status=subprocess.run([*ps,R/'service.ps1','-Action','state'],capture_output=True,timeout=18)
        if status.returncode==0:
            return
        time.sleep(4)
    raise TimeoutError('SSH not available')


def android(label):
    run(label,[*ps,T/'wait-android-fwt4.ps1','-Seconds','180'],b'ANDROID_BOOT_COMPLETED=1')


if __name__=='__main__':
    if sys.argv[1:] == ['--wait-shutdown']:
        assert b'END_SHUTDOWN_SCHEDULED' in (live/'debug-end.log').read_bytes()
        while True:
            result=subprocess.run([*ps,T/'wait-android-fwt4.ps1','-Seconds','55'],capture_output=True,timeout=75)
            with (live/'android-before-restore.log').open('ab') as f:
                f.write(result.stdout)
            if result.returncode==0 and b'ANDROID_BOOT_COMPLETED=1' in result.stdout:
                break
    else:
        wait_ssh()
        run('debug-end',[*ps,R/'service.ps1','-Action','end'],b'END_SHUTDOWN_SCHEDULED')
        android('android-before-restore')
    run('restore-boot',['C:/Program Files/Git/bin/bash.exe','C:/elish-pc/tools/boot/boot-pep12c.sh'],b'Booting')
    wait_ssh()
    run('restore-p1x',[*ps,R/'service.ps1','-Action','rollback'],b'ROLLBACK_SHUTDOWN_SCHEDULED')
    android('android-final')
