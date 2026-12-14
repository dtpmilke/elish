"""Replay the two archived r14 attempts against the r15 disk gate, offline."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / "hfi1r14"
ATTEMPTS = (
    ("live-01", "e0e08635055f42a3907bad986125660e", 3, "logon-check.txt"),
    ("live-02", "06dc3b1ff5d54457b2253dc36d9aeee6", 4, "disk-check.txt"),
)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return path.read_text(encoding="utf-8-sig", errors="replace")


def replay_gate(archive, run, observed_utc):
    # Work on an isolated copy of the gate's input files. No logger, task, or
    # probe is started. r14 did not record the native boot UTC needed by r15.
    # Use a well-formed recorded timestamp as a stand-in. With no boot receipt
    # and no ETL, the gate must deny access for any value of that parameter.
    command = """
        $ErrorActionPreference = 'Stop'
        if (Test-Path -LiteralPath $env:R15_REPLAY_OPTIONS) {
            $tokens = $null
            $parseErrors = $null
            $ast = [Management.Automation.Language.Parser]::ParseFile(
                $env:R15_REPLAY_STARTUP, [ref]$tokens, [ref]$parseErrors)
            if ($parseErrors.Count) { throw 'Startup script has parser errors' }
            $fn = $ast.Find({param($n)
                $n -is [Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Get-R15BootMode'
            }, $true)
            if (!$fn) { throw 'Missing production boot classifier' }
            . ([scriptblock]::Create($fn.Extent.Text))
            $options = Get-Content -LiteralPath $env:R15_REPLAY_OPTIONS -TotalCount 1
            if ((Get-R15BootMode $options) -ne 'debug') { throw 'r14 debug kernel misclassified' }
        }
        . $env:R15_REPLAY_GATE
        $proof = Invoke-R15DiskGate -ResultDir $env:R15_REPLAY_INPUT -Run $env:R15_REPLAY_RUN -BootId $env:R15_REPLAY_BOOT
        if ($null -ne $proof) { throw 'Gate accepted an archive without a DxgKrnl event' }
        'DENIED'
    """
    with tempfile.TemporaryDirectory(prefix="elish-r15-replay-") as tmp:
        work = Path(tmp) / "result"
        shutil.copytree(archive, work)
        env = dict(os.environ, R15_REPLAY_GATE=str(HERE / "gate.ps1"), R15_REPLAY_INPUT=str(work),
                   R15_REPLAY_STARTUP=str(HERE / "startup.ps1"), R15_REPLAY_OPTIONS=str(work / "boot-identity.txt"),
                   R15_REPLAY_RUN=run, R15_REPLAY_BOOT=observed_utc)
        result = subprocess.run(
            ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
             "-Command", command], env=env, capture_output=True, text=True, timeout=30,
        )
        check(result.returncode == 0, f"Production replay failed: {result.stderr}")
        check(result.stdout.strip() == "DENIED", f"Unexpected gate output: {result.stdout!r}")


def verify(attempt, run, boot, disk_log):
    directory = ARCHIVE / attempt
    kd = directory / "fatal"
    session = json.loads(read(directory / "session.json"))
    observer = json.loads(read(directory / "observer.json"))
    fatal = json.loads(read(kd / "fatal-status.json"))
    result = json.loads(read(kd / "result.json"))
    logger_list = json.loads(read(kd / "loggers.json"))
    check(session["run"] == result["run"] == run, f"{attempt}: wrong run identity")
    check(f"READY_TASK Elish-R14-{run} " in read(directory / "installed.txt"), "Missing task receipt")
    check(result["boot"] == observer["boot"] and observer["boot"][0] == boot, "Wrong observation boot")
    check(fatal["BootId"] == boot and fatal["State"] == "target_fatal" and fatal["FatalCollected"],
          "Crash capture missing")
    check(re.search(r"^BUGCHECK_CODE:\s+116\s*$", read(kd / "fatal.txt"), re.M), "Expected 0x116")
    check(logger_list["BootId"] == boot and logger_list["TargetState"] == "target_fatal"
          and logger_list["ExitCode"] == 0 and not logger_list["Errors"], "Invalid KD logger enumeration")
    names = re.findall(r"Logger Id 0x[0-9A-Fa-f]+ @ \S+ Named '([^']+)'", logger_list["Output"])
    check(names and f"ElishFrame14-{run}" not in names, "Unexpected KD logger set")
    check(not list(directory.rglob("*.etl")), "Archive now contains ETL; replay its new evidence")
    disk = read(directory / disk_log)
    skips = [json.loads(line) for line in disk.splitlines() if line.startswith('{"run":')]
    check(len(skips) == 1 and skips[0]["run"] == run and skips[0]["bcd_exit"] == 1,
          "Boot skip record missing or from a different run")
    if attempt == "live-01":
        options = read(directory / "boot-identity.txt").splitlines()[0].split()
        check("DEBUG" in options and "DEBUGPORT=NET" in options and "NODEBUG" not in options,
              "Debug start options missing")
        check(re.search(r"^explorer\s+\d+\s+1\s*$", disk, re.M), "Interactive desktop absent from log")
        coverage = "debug desktop observed; r14 skipped recording after BCD lookup failed"
    else:
        check("frame-series-arm64.exe" in disk and "skipped-boot-" in disk, "Incomplete directory listing")
        check(not re.search(r"^result\s", disk, re.M), "Unexpected result directory")
        coverage = "recovery listing has no result directory; skip record lacks debug-boot identity"
    replay_gate(directory, run, fatal["LastEventUtc"])
    return dict(attempt=attempt, run=run, kd_boot=boot, bugcheck="0x116", kd_loggers=len(names),
                named_capture_logger_at_crash=False, archived_etls=0, disk_evidence=disk_log,
                coverage=coverage, r15_disk_gate="denied", frame_series_eligible=False)


if __name__ == "__main__":
    print(json.dumps([verify(*attempt) for attempt in ATTEMPTS], indent=2))
