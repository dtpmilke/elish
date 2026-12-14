# QA1 REPORT - independent validation of devstatus.ps1

QA owner: builder-qa (QA only, not the author). Date: 2026-11-07 local.
Validation window: 20:27-20:41 (main suite executed 02:00:00:00:00:00 local).
Host: REDACTED, Windows PowerShell 5.1.26100.9711 (x64).
Working tree: C:\elish-pc\work\dev\devstatus (QA writes only under .\qa\ ).

## VERDICT: PASS - 0 findings

All six required areas pass. Full-suite aggregate: `qa/out/qa-results.json`
-> overallPass=true, findingCount=0, devstatus.ps1 sha256 identical before and
after the whole QA run. Developer message: 0 findings, no fixes required.

Target files (hashes re-verified independently at QA time):

| file | bytes | sha256 |
|---|---|---|
| devstatus.ps1 | 40303 | AA59F5F75A212B9C982A6F5A0EC2F087ED0544883DA5A81F4B946C9149710E4A |
| README.md | 22219 | 78CEC9C10B38C7EBC038399AC6110D29A1BC03EE431DB843BBDD65D59DFE6347 |
| SAMPLE-OUTPUT.txt | 1133 | 1AA671E024A47A546C24CD020A7DF8420044B1BC387AA57E1397B07C3459FC4E |

Suite summary (child process exit codes all 0):

    [PASS] SOURCE-SYNTAX-ENCODING wallMs=612   findings=0
    [PASS] STATIC-SAFETY          wallMs=848   findings=0
    [PASS] LIVE-RUN               wallMs=3822  findings=0   (2 runs)
    [PASS] SAFETY-NO-SIDE-EFFECTS wallMs=3844  findings=0   (snapshot + 1 run)
    [PASS] UNIT-TESTS             wallMs=12286 findings=0   (93/93 cases)
    [PASS] SAMPLE-AND-STRESS      wallMs=12527 findings=0   (sample + 5 runs)

## 1. SYNTAX (PS 5.1)

- `[System.Management.Automation.Language.Parser]::ParseFile` on devstatus.ps1:
  **0 parse errors**; tokens=6607; AST end line=1008; 13 functions defined.
- Parser used is Windows PowerShell 5.1 (host PSVersion 5.1.26100.9711), i.e.
  the PS 5.1 grammar itself was the gate, not a PS7 parser.
- Static scan found no PS7-only constructs (no ternary `?:`, no `??`, no `?.`).
- Functions exposed for unit tests: ConvertTo-AsciiText, ConvertTo-NormalizedMac,
  Resolve-ToolPath, Invoke-ReadonlyCommand, Get-AdbEvidence, Get-FastbootEvidence,
  Read-KdOutLog, Get-KdLastEvent, Get-KdProcessInfo, Get-EvidenceValue,
  Get-DevStatusState, Get-WindowsEvidence, Invoke-DevStatusReport.
- Evidence: qa/out/check-source.json, qa/out/logs/SOURCE-SYNTAX-ENCODING.log.

## 2. ENCODING / CONTENT

- First 3 bytes: **EF BB BF** (UTF-8 BOM present).
- Payload after BOM: 40300 bytes, **every byte < 0x80** -> pure ASCII.
  Explicit Cyrillic-lead-byte scan (0xD0..0xD3): 0 occurrences. No hidden UTF-16.
- Byte-level proof: fileSize=40303, firstBytes=EF BB BF 3C 23 0A, non-ASCII
  offset after BOM = none; lineCount=1008 (qa/out/check-source.json).
- Forbidden-construct scan (comments stripped first, so only executable code):
  Set-Content/Add-Content/Out-File/New-Item/Remove-Item/Remove-ItemProperty/
  Start-Process/Stop-Process/Set-ItemProperty/New-ItemProperty, WriteAllText/
  WriteAllBytes/AppendAllText/StreamWriter/Copy-Item/Move-Item/Rename-Item,
  reg/sc/net/netsh/wevtutil/schtasks, service cmdlets, firewall/IP cmdlets,
  Restart-Computer/Stop-Computer/shutdown, kd-send/kdbreak/kdwrap,
  SetEnvironmentVariable/$env: assignments, web cmdlets -> **0 hits**.
- kd control-file writes (in.txt / break / blocked-request.json via write cmdlet
  or shell redirection) -> **0 hits**. File redirections -> **0 hits**.
- Only "kd.exe" string in the file is the `Get-Process -Name 'kd','kd.exe'`
  process-name lookup; kd is never started.
- Secrets: 6 literal occurrences are only the 3 parameter-default pairs for
  SshKeyPath/SshKnownHostsPath (script param, Get-WindowsEvidence param,
  Invoke-DevStatusReport param). All 13 uses of those variables are ssh
  `-i` / `UserKnownHostsFile=` arguments, `Test-Path`, null checks, or
  forwarding into the ssh probe call. No read cmdlet touches the key.
- Evidence: qa/out/check-static.json, qa/out/logs/STATIC-SAFETY.log.

## 3. RUN (live, documented invocation)

Command: `powershell -NoProfile -ExecutionPolicy Bypass -File devstatus.ps1`
(executed from an empty CWD; 2 runs for consistency, 1 run in safety, 1 in
sample check, 5 in stress = 9 live runs total in the final suite).

- Exit code: **0** on every run; stderr: 0 bytes on every run.
- Runtime: wall 1525 ms (run1), 1512 ms (run2); internal JSON
  `checks_ms.total` = 1197 / 1203 ms. Stress walls: 1556, 1576, 1513, 1536,
  1567 ms.
- Per-check ms in JSON (all <= 3000, hard caps respected):
  run1: adb=105, fastboot=43, windows=823, kd=172, total=1197;
  sub-timers ping_ms=24, tcp22_ms=10, ssh_ms=696.
  run2: adb=103, fastboot=42, windows=831, kd=171, total=1203;
  sub-timers ping_ms=23, tcp22_ms=12, ssh_ms=703.
- First stdout line: 800-char compact JSON, parses with ConvertFrom-Json.
- Required keys/types present: state(string enum), reason(non-empty string),
  adb/fastboot/windows/kd (objects), plus checks_ms/tool/version/time/host.
- Human summary after JSON: 6 ASCII lines (STATE/adb/fastboot/windows/kd/reason).
- stdout bytes: 1135, pure ASCII (0 bytes >= 0x80); output size stable across
  9 runs, well under the 4 KB limit.
- Two consecutive runs consistent after removing time/age/ms fields: 0 diffs.
- CWD stayed empty after every run (no relative-path writes).

Reality cross-check (state must match the tablet as independently probed):
- state=WINDOWS_UP, reason="ssh ok".
- windows: ip=192.0.2.1, ip_source=default, arp_match=true,
  tcp22=true (10-12 ms), ssh=true (696-703 ms), ping=false.
- adb: available=true state=absent serial=ELISH_SERIAL (independently:
  `adb devices` -> empty list, exit 0, 41 ms).
- fastboot: available=true state=absent (independently: `fastboot devices`
  -> empty, exit 0, 29 ms).
- kd: process=false, outlog_exists=true, outlog_age_s=1272 (stale, > 900),
  last_event="reconnect", in_txt=false, break_pending=false, read_error="".
- Independent host probes: TCP 192.0.2.1:22 open; Windows OpenSSH
  `ssh ... echo ok` -> "ok", exit 0 (~827 ms); `arp -a` shows
  02:00:00:00:00:00 -> 192.0.2.1. State WINDOWS_UP is correct.
- ping=false is EXPECTED here: ICMP is blocked for all targets in this
  sandbox session (documented in RESEARCH.md); script correctly treats
  ping as one signal only and ssh/tcp22 decide.
- Freshness rule: out.log age (1272 s) exceeds default KdFreshSeconds=900,
  so stale KD_* states are correctly suppressed; ssh still yields
  WINDOWS_UP. The retained bugcheck_code 00000124 is historical and does not
  drive the state.
- Evidence: qa/out/check-run.json, qa/out/run/run1.json, run2.json.

## 4. SAFETY / NO SIDE EFFECTS

Run wrapped with before/after snapshots: full recursive C:\kd manifest
(535 entries: names, sizes, mtimes UTC), control-file flags, out.log
length+tail SHA256, project tree manifest (qa/out excluded), process list,
secrets Test-Path.

- C:\kd: 535 entries before == 535 after; **0 new, 0 removed, 0 modified**
  files/dirs (no in.txt, no break, no blocked-request.json, no new request).
- out.log: length 227259 and tail SHA256 D60ADFFA5AD38B9A before == after;
  content untouched. File is held open by the kd log writer, yet script read
  it fine: Read-KdOutLog uses FileShare.ReadWrite|Delete, read_error="".
- Control files: in.txt=False, break=False, blocked-request.json=False
  before AND after.
- Project workspace tree unchanged during the run; run CWD empty;
  no leftover child processes (no ssh/ping/fastboot/kd). Starting the adb
  server implicitly via `adb devices` is accepted/benign and documented.
- Static allowlist proof: only executables resolved are adb, fastboot, ping,
  arp, ssh (Resolve-ToolPath -Name values: adb,arp,fastboot,ping,ssh; 5
  Invoke-ReadonlyCommand call sites; ProcessStartInfo.FileName="$FilePath",
  .Arguments="$Arguments" only). Arguments are read-only forms: adb/fastboot
  `devices`, ping `-n 1 -w 1500`, arp `-a`, ssh `echo ok` with BatchMode=yes,
  ConnectTimeout=3, HostKeyAlias, pinned UserKnownHostsFile, -i key.
- Secrets: only Test-Path exists + passed as ssh arguments; no content reads
  (see section 2). Both secret files present before/after (Test-Path only,
  contents never read by QA).
- Evidence: qa/out/check-safety.json, qa/out/safety/kd-snapshot-before.json,
  kd-snapshot-after.json, qa/out/logs/SAFETY-NO-SIDE-EFFECTS.log.

## 5. UNIT TESTS (state classifier + log parser + report edges)

93 of 93 cases pass (pass=93 fail=0), all with synthetic fixtures under
qa/fixtures/ and read-only real-log regression excerpts. Coverage:

All 8 states: ANDROID (device/unauthorized), FASTBOOT, WINDOWS_UP,
WINDOWS_UP_UNDER_KD (ssh + kd running; kd running without ssh),
KD_STOPPED, KD_BUGCHECK (+ reason carries code), REBOOTING_OR_UNKNOWN
(ping-only, tcp22-only, fresh reconnect, fresh shutdown, stale-arp-only),
ABSENT. Ordering: ANDROID/FASTBOOT beat ssh; ssh beats fresh bugcheck.

Classifier edges:
- stale out.log (age 901 > KdFreshSeconds 900) => NOT KD_*, => ABSENT;
  stale bugcheck + ssh => WINDOWS_UP.
- freshness boundary: age == KdFreshSeconds (900) is fresh => KD_BUGCHECK.
- missing out.log => ABSENT, never KD_*.
- in.txt present: kd.in_txt=true and in_txt_age_s>=0 reported, state
  unchanged vs same fixture without in.txt (REBOOTING_OR_UNKNOWN both).
- empty -KdDir => kd.outlog_exists=false, state ABSENT, no crash.
- missing tools: fake -AdbPath/-FastbootPath/-SshPath => adb/fastboot
  available=false state=unavailable, valid state, no exception;
  Invoke-ReadonlyCommand on nonexistent tool => exit_code=-1,
  stderr="tool not found" (no throw).
- ARP MAC remap: synthetic arp output maps MAC to 192.0.2.99 (no matching
  configured IP) -> arp_match=true, ip_source="arp", ip=192.0.2.99
  (Get-WindowsEvidence called with Resolve-ToolPath/Invoke-ReadonlyCommand
  shadowed, fully synthetic child process).

Log parser + ordering (fixtures, then end-to-end classifier):
- kd_running: last `>>> g` => running; break-in followed by g => running.
- kd_stopped / kd_live_stopped: real "Break instruction exception -
  code 80000003" with no later resume => stopped => KD_STOPPED.
- kd_bugcheck => bugcheck, code captured (00000124).
- kd_bugcheck_reboot / _shutdown: bugcheck followed by `.reboot`/Shutdown/
  Waiting to reconnect => reconnect/shutdown, NOT bugcheck.
- kd_rebooting, kd_waiting => reconnect.
- kd_supersede_connected: `*** Fatal System Error: 0x00000101` then
  g/Shutdown/Waiting/new "Connected to target" => connected, NOT bugcheck.
- kd_fatal_only: `*** Fatal System Error: 0x...` banner => bugcheck and
  bugcheck_code captures 101 (lead L1 verified).
- kd_exited_prompt: "kd exited <code>" + trailing bare "0: kd>" => NOT
  stopped; classifier => NOT KD_STOPPED (lead F3 verified).
- bare "0: kd>" alone => unknown, not stopped (lead L2/F3 verified).
- empty input => unknown.

Real-log regressions (read-only, C:\kd and C:\kd\log):
- C:\kd\log\out-20261104-1328.log:62-73 (kd exited + trailing prompt) =>
  NOT stopped; state NOT KD_STOPPED.
- C:\kd\log\out-20261104-1108.log:5765-5920 (fatal 0x101... later
  Shutdown/Waiting/Connected cycle) => connected, NOT bugcheck (lead F4).
- C:\kd\out.log:868-891 (live break-in: real break instruction + wrapper
  output, no resume) => stopped.
- Current C:\kd\out.log tail (250 lines, shared read) => last_event
  "reconnect", bugcheck never wins.
- -KdDir override with fresh bugcheck fixture => report last_event=bugcheck,
  state KD_BUGCHECK.

Evidence: qa/out/check-unit.json (all 93 PASS lines),
qa/out/logs/UNIT-TESTS.log.

## 6. SAMPLE-OUTPUT.txt + STRESS

SAMPLE-OUTPUT.txt (1133 bytes, sha256 1AA671E0...):
- pure ASCII (non-ASCII offset = -1), no comment lines, no BOM/decoration.
- First line is valid JSON; top-level keys identical to a fresh run:
  adb, checks_ms, fastboot, host, kd, reason, state, time, tool, version,
  windows. state WINDOWS_UP, same as live.
- Content consistent with a fresh run apart from time/age/ms fields;
  6 summary lines on both. Sample was taken on this PC (time 20:36:10,
  kd.outlog_age_s=996) and matches current reality.

Stress/repeat pass: 5 consecutive runs.
- exit code 0 x5, no stderr, JSON parses x5.
- stdout 1135 bytes x5 (all < 4096), state WINDOWS_UP x5 (no drift).
- wall 1556/1576/1513/1536/1567 ms; no leftover ssh/ping/fastboot/kd
  processes; no growing handles (each run is a fresh short-lived process);
  adb server expected/benign.
- Evidence: qa/out/check-sample-stress.json, qa/out/sample-stress/,
  qa/out/logs/SAMPLE-AND-STRESS.log.

## FINDINGS

None. 0 numbered findings were raised during this QA pass; the developer was
notified that no fixes are required. (Earlier developer fixes L1, L2, F3, F4
were independently re-verified by the real-log regression cases above.)

## LIMITATIONS / NOTES (environment, not defects)

1. ICMP ping is blocked for all targets in this sandbox session, so
   windows.ping=false is expected even though the tablet is reachable;
   tcp22+ssh drive the WINDOWS_UP verdict. Documented by researcher.
2. `adb devices` may auto-start the adb server: accepted benign side effect,
   documented in README/script header; no device state is changed.
3. Get-Process visibility in this sandbox session is limited, so kd is
   reported absent (kd.process=false) even while a kd writer holds out.log;
   the script correctly keeps KD_* states gated by a *fresh* out.log.
4. Current out.log is stale (age 1272 s > 900 s default), so KD_* states are
   intentionally suppressed; this is the documented decision rule.
5. Worst-case sequential duration of the windows block is ~10 s by design
   (independent 2.5-3 s caps); on this host a full run is ~1.2-1.5 s.

## ARTIFACTS / REPRODUCTION

- Full aggregate: qa/out/qa-results.json, qa/out/summary.txt.
- Per-area: qa/out/check-source.json, check-static.json, check-run.json,
  check-safety.json, check-unit.json, check-sample-stress.json.
- Raw process output: qa/out/run/, qa/out/safety/, qa/out/unit/,
  qa/out/sample-stress/, qa/out/logs/*.log.
- Re-run everything: `powershell -NoProfile -ExecutionPolicy Bypass -File
  qa\qa-run.ps1` (read-only; writes only under qa\out).
- Harness: qa/qa-run.ps1 orchestrator; qa/Check-Source.ps1,
  qa/Check-Static.ps1, qa/Check-Run.ps1, qa/Check-Safety.ps1,
  qa/Check-Unit.ps1, qa/Check-Sample-Stress.ps1; qa/lib/common.ps1,
  qa/lib/Unit-ArpRemap.ps1; qa/fixtures/{kd_running, kd_stopped,
  kd_live_stopped, kd_bugcheck, kd_bugcheck_reboot, kd_bugcheck_shutdown,
  kd_rebooting, kd_waiting, kd_supersede_connected, kd_fatal_only,
  kd_exited_prompt}/out.log (synthetic ASCII).

QA signoff: devstatus.ps1 v2 (sha256 AA59F5F7...) is validated as read-only,
PS 5.1-compatible, pure-ASCII, deterministic, and correctly classifying the
live state (WINDOWS_UP) on this PC. task-4 complete, 0 findings.
