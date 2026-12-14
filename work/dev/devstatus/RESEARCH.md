# RESEARCH.md - devstatus: host/device environment + kd-log format facts

Owner: researcher (task-1). Date: 2026-11-07, local time UTC+4. Everything below was verified
read-only from this PC. Probes were one-shot with <=3 s budget (measured); no device control
actions (no kd-send / kdbreak / kdwrap, no ssh-adb-fastboot control, no writes to C:\kd).
Line numbers are physical 1-based line numbers as reported by the file reader/grep on the files
as they are NOW; for machine logic ALWAYS use byte offsets (see 4.10).

Legend: **FACT** = directly observed (command + result, or file:line). **HYPOTHESIS** = my
interpretation, not yet proven. **RISK** = constraint that can break the devstatus classifier.

---

## 1. Environment facts (verified 2026-11-07 20:27-20:30 local)

### 1.1 Tool availability (FACT)

| Tool | Command used | Result |
|---|---|---|
| adb | `Get-Command adb` | `C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe` |
| fastboot | `Get-Command fastboot` | same platform-tools dir, `fastboot.exe` |
| ssh (bare) | `Get-Command ssh` | `C:\Program Files\Git\usr\bin\ssh.exe` - this one is BROKEN here (see 1.2) |
| ssh (Windows) | `Test-Path C:\WINDOWS\System32\OpenSSH\ssh.exe` | True (exists) |
| ping | `Get-Command ping` | `C:\WINDOWS\system32\PING.EXE` (but ICMP is blocked here, see 1.5) |
| tasklist | `Get-Command tasklist` | `C:\WINDOWS\system32\tasklist.exe` (but access-denied here, see 1.7) |
| git | `Get-Command git` | `C:\Program Files\Git\mingw64\bin\git.exe` |
| kd / kdwrap | `Get-Command kd`, `Get-Command kdwrap` | NOT_FOUND - not on PATH; kd.exe is launched from the WindowsApps path by the wrapper |

### 1.2 Git ssh.exe is broken under this sandbox (FACT)

- `& 'C:\Program Files\Git\usr\bin\ssh.exe' -V` -> **exit=-1073741502** (= 0xC0000142,
  STATUS_DLL_INIT_FAILED), stderr:
  `fatal error - NtCreateDirectoryObject(\BaseNamedObjects\msys-2.0S5-1888ae32e00d56aa): 0xC0000022`
  (0xC0000022 = STATUS_ACCESS_DENIED).
- **RISK:** any script that calls bare `ssh` will hit this broken Git ssh. The working binary is
  `C:\WINDOWS\System32\OpenSSH\ssh.exe` and must be invoked by full path.

### 1.3 Windows OpenSSH works (FACT)

- `& 'C:\WINDOWS\System32\OpenSSH\ssh.exe' -V` -> exit=0, version string (on stderr):
  `OpenSSH_for_Windows_9.5p2, LibreSSL 3.8.2`.
- One allowed probe to the tablet (exact command, 20:28):
  `C:\WINDOWS\System32\OpenSSH\ssh.exe -o BatchMode=yes -o ConnectTimeout=3 -o HostKeyAlias=192.0.2.1 -o UserKnownHostsFile=C:\elish-pc\secrets\known_hosts.elish -i C:\elish-pc\secrets\elish_ed25519 user@192.0.2.1 "echo ok"`
  -> **exit=0, elapsed_ms=772, output `ok`**. (Did exactly one probe, no further commands run.)

### 1.4 TCP 192.0.2.1:22 is OPEN (FACT)

- `TcpClient.BeginConnect('192.0.2.1',22)` -> `tcp 192.0.2.1:22 = OPEN`, elapsed_ms=72.

### 1.5 ICMP is blocked for ALL targets, including loopback (FACT)

- `ping -n 1 -w 800 127.0.0.1` -> **exit=1**, `PING: transmit failed`, 100% loss.
- `ping -n 1 -w 800 192.0.2.1` -> **exit=1**, 100% loss (same failure).
- **RISK:** `ping`/`Test-Connection`/`Test-NetConnection` without `-Port` must NEVER be used as
  state evidence here: they fail even for 127.0.0.1, so "ping=false" carries zero information.

### 1.6 ARP works; Get-NetNeighbor does NOT (FACT)

- `arp -a` -> on Interface 192.0.2.1: `192.0.2.1  02:00:00:00:00:00  dynamic`.
  (This is the fixed tablet MAC from docs/RUNBOOK.md:23; the 192.0.2.1 interface is this PC's
  LAN address. HYPOTHESIS: PC LAN IP changes, so don't hardcode it.)
- `Get-NetNeighbor -IPAddress 192.0.2.1` and `Get-NetNeighbor -AddressFamily IPv4` ->
  **"Access denied" / "Отказано в доступе"** (sandbox denial).
- Note: docs/RUNBOOK.md:24 recommends `Get-NetNeighbor` by MAC - that recommendation is NOT usable
  in this sandbox. `arp -a` (subprocess) is the working read-only alternative.

### 1.7 tasklist is access-denied; Get-Process works (FACT)

- `tasklist /FI "IMAGENAME eq kd.exe"` -> exit=1, `ERROR: Access denied` (same for `tasklist /NH`).
- `Get-Process -Name kd -ErrorAction SilentlyContinue` -> **$null, NO error** (no kd process now).
- `Get-Process -Name kd` without `-ErrorAction` would emit a non-terminating error when no process
  exists - always pass `-ErrorAction SilentlyContinue` and test for $null.

### 1.8 Target is booted into WINDOWS, not Android/bootloader (FACT + inference)

- `adb devices` -> exit=0, 35 ms, list is EMPTY (no Android device attached).
- `fastboot devices` -> exit=0, 29 ms, no output (not in bootloader).
- SSH to 192.0.2.1:22 works (1.4, 1.3).
- Therefore (inference): the tablet kernel/Windows is UP and reachable; it is not in Android and
  not in fastboot. Combined with 1.9, the current real state is "Windows up, kd detached".

### 1.9 Current kd state (FACT)

- `Get-Process -Name kd -ErrorAction SilentlyContinue` -> **no kd process** (checked 20:27 and
  20:30).
- `C:\kd\out.log`: Length=227259, LastWriteTime=**2026-11-07 20:19:33**; current time 20:30:03 ->
  log frozen for ~10.5 min, unchanged during re-check (byte-identical size 227259 both times).
- Tail (C:\kd\out.log:2181-2184):
  `Shutdown occurred at (Sat Nov  7 20:19:32.803 2026 (UTC + 4:00))...unloading all symbol tables.`
  then `Using NET for debugging` / `Opened WinSock 2.0` / `Waiting to reconnect...`.
- There is NO `kd exited ...` line in current out.log (grep: 0 matches; the only start header is
  line 1). HYPOTHESIS: the kdwrap powershell wrapper (pid unknown) died/was closed without reaching
  kdwrap.ps1:23; kd.exe pid 10332 is gone. Not proven - process list cannot distinguish wrapper
  (powershell.exe) reliably without cmdline access (not tested).
- Test-Path only: `C:\kd\in.txt`=False, `C:\kd\break`=False, `C:\kd\blocked-request.json`=False,
  `C:\kd\out.log`=True. `C:\kd\requests` exists with many old kd-send JSONs (last 2026-11-04).
  `C:\kd\.kd-send.lock` exists, 0 bytes, 2026-11-03. `C:\kd\break.log` exists, 60 bytes,
  UTF-16, mtime 2026-11-07 20:15:19, content: `sent ctrl-c to 10332 : True`.
- **This is the important live case:** SSH works (Windows is UP) while out.log ends with
  `Waiting to reconnect...` after a bugcheck/reboot. A classifier that trusts the log tail alone
  would report BUGCHECK/REBOOTING - that is wrong for the live machine.

### 1.10 Secrets (existence only - contents never read) (FACT)

- `Test-Path C:\elish-pc\secrets\elish_ed25519` -> True.
- `Test-Path C:\elish-pc\secrets\known_hosts.elish` -> True.
- docs/CLAUDE.md:49-50 requires `-o HostKeyAlias=192.0.2.1 -i <secrets>\elish_ed25519`;
  tablet IP changes every boot, MAC 02:00:00:00:00:00 is the stable identifier.

### 1.11 Timing measurements (FACT, all well under the 3 s budget)

adb 35 ms; fastboot 29 ms; TCP22 connect 72 ms; ssh echo 772 ms; Get-Process <10 ms; arp -a <20 ms;
ping fails immediately (<50 ms). No probe hung.

---

## 2. kd log format facts

### 2.1 Who writes what (FACT; source: C:\elish-pc\tools\kd\kdwrap.ps1)

- kdwrap.ps1:3 `$kd = Join-Path (Get-AppxPackage Microsoft.WinDbg).InstallLocation 'amd64\kd.exe'`
  (fallback Windows Kits path kdwrap.ps1:4). Actual binary from out.log:1:
  `C:\Program Files\WindowsApps\Microsoft.WinDbg_1.2610.1001.0_x64__8wekyb3d8bbwe\amd64\kd.exe`.
- kdwrap.ps1:7 launches `kd.exe -b -k net:port=50005,key=... -y srv*C:\sym*https://msdl.microsoft.com/download/symbols`.
- kdwrap.ps1:12 writes the header line `>>> kdwrap start <ISO8601> pid=<kd pid> <kd.exe path>`.
- kdwrap.ps1:19 on `C:\kd\break` -> writes `>>> [break-in]` and starts kdbreak.ps1 (Ctrl+C injection; see kdbreak.ps1:12/17).
- kdwrap.ps1:20 on `C:\kd\in.txt` -> writes `>>> <exact file content>` then feeds content to kd stdin.
- kdwrap.ps1:23 on kd exit -> writes `kd exited <exitcode>` (the ONLY writer of this line).
- Consequence: **every line that starts with `>>> ` is wrapper-side echo, NOT target output.**
  kd-send-core.ps1:43 implements the same rule (`if ($line -match '^\s*>>>') { continue }`).

### 2.2 Exact marker lines and their meaning (all FACT, each line cited)

| Marker text | Meaning | Example (path:line) |
|---|---|---|
| `>>> kdwrap start <ts> pid=<pid> <kd.exe>` | kdwrap+debugger session start; anchor for parsing a log that may contain several sessions | C:\kd\out.log:1 |
| `Kernel Debug Target Status: [no_debuggee]; Retries: [0] times in last [7] seconds.` | kd is up but has no target yet | C:\kd\out.log:32 |
| `Waiting to reconnect...` | KDNET transport waiting for target: at startup before first connect, and after target shutdown/reboot/link loss | C:\kd\out.log:33, :2184; C:\kd\log\out-20261105-144929-shut.log:59 |
| `Connected to target <ip> on port 50005 on local IP <ip>.` | KDNET link established to target | C:\kd\out.log:34; shut.log:40 |
| `Kernel Debugger connection established.` / `Connected to Windows 10 26100 ARM 64-bit (AArch64) target at (...)` | target kernel attached, debug session time + uptime known | C:\kd\out.log:36-37 |
| `KDTARGET: Refreshing KD connection` | KD transport refresh/reconnect event. Appears at boot and later; once (2026-11-04) break-in stopped working right after it (docs/RUNBOOK.md:67) - do not read as "healthy" by itself | C:\kd\out.log:363, :1171 |
| `>>> [break-in]` | wrapper echo written BEFORE Ctrl+C injection; the real halt follows as a Break instruction line | C:\kd\out.log:868, :918; C:\kd\log\out-20261104-1718-bsod.log:245 |
| `Break instruction exception - code 80000003 (first chance)` + `THIS IS NOT A BUG OR A SYSTEM CRASH` banner + `nt!DbgBreakPoint` `brk #0xF000` | target halted at DbgBreakPoint: the STOPPED-at-debugger signal (after break-in, or after bugcheck; see below) | C:\kd\out.log:869-885, :919-935, :1100-1116, :2160, :2171 |
| `A fatal system error has occurred.` (also `Debugger entered on first try; Bugcheck callbacks have not been invoked.`) | kd is looking at a real bugcheck context | C:\kd\out.log:2162, :2164, :2172 |
| `*** Fatal System Error: 0x00000124` (hex code included) | KD-reported bugcheck code line (printed by target/KD, not by .bugcheck) | C:\kd\out.log:1173; C:\kd\log\out-20261104-1124.log:327 (0x101); out-20261104-1108.log:5773 (0x101), :8108 (0xA), :11500 (0x124), :13979 (0xC2) |
| `>>> .bugcheck` echo then `<N>: kd> Bugcheck code 00000124` | bugcheck code only exists because a human/tool SENT .bugcheck; its absence does NOT mean no bugcheck | C:\kd\out.log:2177-2178; out-20261104-1108.log:5927 (`Bugcheck code 00000000`), :9248 (0000000A), :13993 (000000C2) |
| `Shutdown occurred at (<date>)...unloading all symbol tables.` | target shut down (OS reboot/poweroff, incl. after `.reboot`) | C:\kd\out.log:2181; shut.log:56; out-20261104-1108.log:110, :213, :2482... |
| `kd exited <code>` | kdwrap's final line when kd.exe exits; wrapper can also exit without it (then log just freezes) | out-20261104-1718-bsod.log:246 (`kd exited -1`); out-20261106-1036.log:213 (`kd exited 1073807364` = 0x40010004); out-20261104-1108.log:234/290 (`kd exited -1073741571`) |
| `<N>: kd>` / `kd>` prompts | debugger prompt: target is broken in / ready; N = processor number, may be omitted | see 2.3 |

### 2.3 Prompt-line facts and ambiguity (FACT)

- Prompt forms observed: `kd> ` (no processor number; e.g. out.log:51 `kd> kd> *** Bp expression ...`,
  archive out-20261104-1108.log:5927 `kd> Bugcheck code 00000000`), and `N: kd> ` with a processor
  number: `4: kd>` (out.log:937), `6: kd>` (:887), `0: kd>` (:2158), `1:`/`2:`/`7:` in archives.
- Prompt can be duplicated on one line (`kd> kd>` at :51), can be embedded after other text, and the
  first output token can share the line with the prompt:
  `0: kd> TLMM-BEGIN` (:1118), `0: kd> SetContext failed, 0xD0000001` (:2158),
  `0: kd> Break instruction exception - code 80000003` (:2171).
- `>>> ` echoes and target output can interleave / appear out of natural order:
  `SCAN-END` at :2154 then `>>> g` at :2157; blank lines between `A fatal system error` copies
  (:2162,:2164,:2166-2167); in archive out-20261104-1108.log:2482 a `CLKEN ...` target line and
  `Shutdown occurred at ...` are on the SAME physical line.
- **RISK:** never require the prompt at column 0 or at end of line; never use prompt presence as the
  only stopped/running discriminator.

### 2.4 How to tell the five operational states (rules derived from the fixtures)

(a) **Kernel RUNNING under kd**
FACT pattern: last wrapper echo is `>>> g` (or other command), the log then contains target-side
debug output only (`elishwav: ...` 83 lines in current out.log; `CLKEN ...` in archives) and/or
silence; no new prompt+output appears after that echo; kd process is alive; out.log keeps growing.
Example: C:\kd\out.log:892 `>>> g` followed by target output :893-917.

(b) **Kernel STOPPED at break/prompt awaiting a command**
FACT pattern: last significant event is `Break instruction exception - code 80000003 (first chance)`
with the banner, OR a prompt line followed by the output of the last sent command; kd process alive;
commands now get responses (kd-send-core.ps1:42-45 ACK contract). Examples: out.log:868-887
(break-in, banner, then `>>> lm m ...` answer at :887-891), :918-937, :1100-1118.

(c) **BUGCHECK hit**
FACT pattern: `A fatal system error has occurred.` and/or `*** Fatal System Error: 0x<code>` after the
last connection/start event. Optional `Bugcheck code XXXXXXXX` if `.bugcheck` was sent. Note the
current file shows the full ordering: bugcheck report :1173, then ~3 min of further command output
(scans), then `>>> g` :2157 -> `0: kd> SetContext failed` :2158 -> Break instruction :2160 ->
`A fatal system error has occurred.` :2162 -> `>>> .bugcheck` :2177 -> `Bugcheck code 00000124`
:2178 -> `>>> .reboot` :2180 -> `Shutdown occurred ...` :2181. So a bugcheck is NOT immediately
followed by shutdown, and multiple fatal/break lines can repeat.

(d) **Target gone / rebooting**
FACT pattern: `Shutdown occurred ... unloading all symbol tables.` and/or `Waiting to reconnect...`
after it, with no later `Connected to target`. If kd is still alive, kd waits and reconnects when the
target boots. Example: current out.log ends :2184 `Waiting to reconnect...` (but kd is NOT alive -
see (e)); clean short example archive out-20261105-144929-shut.log:56 shutdown, :59 waiting.

(e) **Stale log after kd exit / detached kd**
FACT pattern: no kd process AND out.log mtime frozen. Tail may be `kd exited N` (clean wrapper exit;
out-20261104-1718-bsod.log:246) or an arbitrary last event without `kd exited` (current file; wrapper
died). Must be cross-checked with a network probe: SSH works now -> Windows is UP, kd is detached,
log is historical => state must be "Windows up / kd absent / log stale", NOT "rebooting".

---

## 3. kd process detection facts

- **kd.exe location**: launched by kdwrap.ps1:3-4 from
  `(Get-AppxPackage Microsoft.WinDbg).InstallLocation\amd64\kd.exe`; actual path recorded in
  out.log:1: `C:\Program Files\WindowsApps\Microsoft.WinDbg_1.2610.1001.0_x64__8wekyb3d8bbwe\amd64\kd.exe`.
  `Get-Command kd` -> NOT_FOUND (WindowsApps is not on PATH). [FACT]
- **Process name is `kd`** (used by `Get-Process -Name kd`). [FACT]
- **tasklist is unusable in this sandbox**: `ERROR: Access denied`, exit 1 (also `tasklist /NH`).
  `Get-Process` works. So detection recipe:
  `$p = Get-Process -Name kd -ErrorAction SilentlyContinue; if ($null -eq $p) { 'no kd' } else { 'kd running, pid ' + $p.Id }`
  -> now prints `no kd` with no error. [FACT]
- Hardening note: also catch exceptions around Get-Process and treat an exception as UNKNOWN rather
  than "absent" (not observed here, HYPOTHESIS about policy edge cases).
- The wrapper itself is `powershell.exe` (kdwrap.ps1 is run via `powershell -File ...` per
  docs/RUNBOOK.md:12); `Get-Command kdwrap` -> NOT_FOUND. There is no `kdwrap` process name to look
  for; detecting the wrapper would require a cmdline query (CIM/Win32_Process) - NOT tested, treat as
  open question. [FACT + HYPOTHESIS]
- Producer files (Test-Path only, 20:30): `C:\kd\in.txt` absent, `C:\kd\break` absent,
  `C:\kd\blocked-request.json` absent. `C:\kd\.kd-send.lock` exists (0 bytes, 2026-11-03) but its
  mere existence is not a held lock: kd-send-core.ps1:90 opens it with FileShare.None and a closed
  process releases the share; stale file is expected and harmless (HYPOTHESIS: it will not block a
  future kd-send).
- `C:\kd\requests\` holds ~150 request/result JSON pairs from 2026-11-03/04 (no recent activity).
  The ACK wire contract is fully specified in C:\elish-pc\tools\kd\kd-send-core.ps1:
  payload `"<cmd>; .echo __KD_ACK_<32hex>_END__"` on ONE physical line (:108), byte offset captured
  before send (:98), ACK accepted only as a whole output line optionally prefixed by one or more
  `kd>`/`N: kd>` prompts, `>>>` echo lines skipped (:42-45), timeout writes blocked-request.json
  (:147-155). Result states: acknowledged / dispatched_not_completed / timeout_unknown /
  timeout_dispatch_unknown (:133-151). Sample result JSON (acknowledged) exists in
  C:\kd\requests\00b1d24155e94f419c0f406f92b9662c.result.json.
- `C:\kd\break.log` is written by kdbreak.ps1:12/17 as **UTF-16** (the plain text reader reports it
  as binary). Current content: `sent ctrl-c to 10332 : True` (mtime 20:15:19, pid matches out.log:1
  kd pid 10332). Note: out.log:1100 shows a Break instruction at/after that time but there is NO
  `>>> [break-in]` echo before it -> the Ctrl+C did not come through the wrapper's C:\kd\break path.
  HYPOTHESIS: kdbreak.ps1 was invoked directly (not via kdwrap), so the `>>> [break-in]` echo is
  optional even when a break-in happened.

---

## 4. Constraints / risks for the state classifier the developer will write

4.1 **Stale log vs live state (the live case RIGHT NOW).** out.log ends with `Shutdown occurred`
   :2181 and `Waiting to reconnect...` :2184, mtime 20:19:33 (now 20:30:03, unchanged for ~10.5 min),
   and no kd process exists; but SSH to 192.0.2.1 works (772 ms, `ok`) and TCP:22 is open.
   => Windows is UP, kd is DETACHED, the log is historical (session started 19:36:14, bugcheck 0x124
   at ~20:19:32, reboot). A tail-only classifier would wrongly say BUGCHECK/REBOOTING. The classifier
   MUST combine log + kd process + network probe. [FACT]

4.2 **Multiple sessions can share one log file** if it is not rotated (docs/RUNBOOK.md:15-16 says to
   rotate on kd restart; archives confirm: out-20261104-1108.log contains several `kd exited` lines
   :234/:290/:7587 and many `Shutdown occurred` lines). The classifier must anchor on the LAST
   `>>> kdwrap start` line and ignore earlier sessions (or better: capture the byte offset at start
   and only parse the suffix). [FACT]

4.3 **Prompt-line ambiguity.** `kd>`/`N: kd>` can appear at line start, embedded mid-line, twice on a
   line, and can share a line with output or with the Break/fatal message (:1118, :2158, :2171).
   A prompt can also be leftover echo of a command whose target is still running. Do not use prompt
   presence as the sole STOPPED signal; prefer the ordered marker rules in 2.4. [FACT]

4.4 **Wrapper echo vs target output.** All `>>> ` lines are host-side echo (kdwrap.ps1:12/19/20) and
   must be skipped when parsing target state (kd-send-core.ps1:43). Multi-line in.txt payloads get
   the `>>> ` prefix only on the first physical line (kdwrap.ps1:20) - continuation lines may look
   like target output. [FACT]

4.5 **Bugcheck ordering.** The current fixture proves a bugcheck is reported once (`*** Fatal System
   Error` :1173), commands keep working while broken in at the bugcheck, and `.bugcheck`/`.reboot`
   may be sent minutes later (:2177/:2180). `Bugcheck code ...` exists only if `.bugcheck` ran.
   `Shutdown occurred` is the reliable reboot/poweroff evidence, not the `.reboot` echo. [FACT]

4.6 **"No kd process" does not imply the target is down.** docs/CLAUDE.md:63 / RUNBOOK.md:13 say a
   debug-enabled Windows that boots with NO kd attached goes into reboot - that is a boot-time
   condition. Here Windows is up with no kd (kd was attached at 19:36, later detached). The
   classifier must not infer target-down from kd absence alone; probe TCP:22/SSH. [FACT + docs]

4.7 **ICMP unavailable for all targets, incl. 127.0.0.1.** ping=false must never dominate or even
   contribute to state (it fails for localhost here). Use raw TCP connect to :22 (+ one SSH `echo ok`
   for definitive liveness). [FACT]

4.8 **SSH binary/paths.** Bare `ssh` = broken Git ssh (msys NtCreateDirectoryObject 0xC0000022,
   exit -1073741502); use `C:\WINDOWS\System32\OpenSSH\ssh.exe` by full path. Key and known_hosts
   exist (Test-Path True); required options: `-o BatchMode=yes -o ConnectTimeout=3
   -o HostKeyAlias=192.0.2.1 -o UserKnownHostsFile=C:\elish-pc\secrets\known_hosts.elish
   -i C:\elish-pc\secrets\elish_ed25519`. Target IP changes each boot (docs/CLAUDE.md:49); current
   .207 is a snapshot, MAC 02:00:00:00:00:00 is the stable ID, and Get-NetNeighbor (docs/RUNBOOK.md:24)
   is access-denied -> use `arp -a` or scan port 22 in 192.0.2.1/24. [FACT + docs]

4.9 **No per-line timestamps.** out.log lines carry no time except the occasional kd timestamps
   (`Connected to ... target at (...)`, `Shutdown occurred at (...)`). Freshness must come from file
   mtime / size / byte offset. kdwrap writes with AutoFlush (kdwrap.ps1:11), so mtime advances when
   lines are emitted; a frozen mtime means the producer is not writing (stale or quiet - see 4.10).
   [FACT]

4.10 **Prefer byte offsets over line counts when polling.** Measure-Object counts 2167 lines vs 2184
   reported by the reader/grep on the same file (mixed line endings/tool counting) - line numbering
   is fine for documentation, byte offsets (as kd-send-core.ps1:98 does) are exact for protocol.
   Also read the log with FileShare.ReadWrite|Delete (kd-send-core.ps1:30) to tolerate a live writer;
   plain reads worked here but the log was frozen, so live-writer concurrency is UNTESTED. [FACT +
   RISK]

4.11 **Freshness alone is not state.** A running kernel under kd can be silent for minutes between
   debug prints, so "no new bytes" does not mean stopped/crashed; report last-known state + log age.
   Only combine frozen log + no kd + failed TCP/SSH into an UNKNOWN/offline verdict. [HYPOTHESIS -
   needs live validation]

4.12 **Classifier must stay strictly read-only** on C:\kd: no writing in.txt/break/blocked-request,
   no kd-send/kdbreak/kdwrap runs (this task's rules), and today writing them would be pointless and
   poisoning because the wrapper is not running. Only workspace files may be written. [rule]

4.13 **`>>> [break-in]` is optional evidence** (see 3): a break-in can be injected outside the
   wrapper, producing a Break instruction with no echo. Key STOPPED detection on
   `Break instruction exception - code 80000003`, not on the echo. [FACT + HYPOTHESIS]

4.14 The tablet may be in Android or fastboot instead of Windows: `adb devices` (serial ELISH_SERIAL per
   docs/CLAUDE.md:46) and `fastboot devices` are the probes; both are EMPTY now. The classifier should
   include these two cheap probes (35/29 ms) before declaring target-down. [FACT]

---

## 5. Recommended decision rules (short list) and open questions

Recommended evaluation order (read-only, no ICMP, no bare ssh, no writes):

1. Read `C:\kd\out.log` with share ReadWrite; find the LAST `>>> kdwrap start` line (byte offset).
   No such line -> UNKNOWN_STALE (log not from kdwrap).
2. `Get-Process -Name kd -ErrorAction SilentlyContinue` -> kdPresent (bool).
3. Probe target liveness with raw TCP 192.0.2.1:22 (<=1.5 s). If open, optionally one SSH
   `echo ok` (<=3 s) for definitive Windows-up confirmation. Also collect `adb devices` /
   `fastboot devices` (empty = neither Android nor bootloader).
4. If kd absent: if SSH ok -> **WINDOWS_UP_KD_DETACHED** (+ log age, last marker) - never report
   BUGCHECK/REBOOTING from the old log. If SSH fails and TCP closed -> UNKNOWN_OFFLINE (could be
   Android/bootloader/off; adb/fastboot tell more).
5. If kd alive: parse only the suffix after the anchor and take the marker with the greatest byte
   offset, with this priority for the final state:
   - `A fatal system error has occurred.` or `*** Fatal System Error: 0x...` after last connection
     -> **BUGCHECK** (include code; include `Bugcheck code ...` if present).
   - `Shutdown occurred ...` / `Waiting to reconnect...` with no later `Connected to target`
     -> **NO_TARGET / REBOOTING**.
   - `Kernel Debugger connection established.` / `Connected to Windows ...` -> attached; then
     - `Break instruction exception - code 80000003` after the last `>>> g` (or after `>>> [break-in]`)
       -> **STOPPED** (awaiting command);
     - last wrapper echo is `>>> g` (or another command) followed by target prints/silence and no
       prompt response -> **RUNNING**;
     - `>>> [break-in]` with no Break instruction within ~30 s -> **BREAKIN_LOST / UNKNOWN_TRANSPORT**
       (docs/RUNBOOK.md:29,67).
6. Never use ping. Never use bare `ssh`. Never treat `>>> ` echoes, prompt fragments, or `.reboot`
   echo as target state. Report `log_age`, `last_marker`, `bugcheck_code`, `log_offset` fields so the
   consumer can see evidence, not just a label.

Open questions for the lead:
- Which exact state names/HTTP fields does devstatus need? Is "stale" a state or a modifier (age)?
- Is target IP discovery required, or is 192.0.2.1 fixed for this session? Full /24 port-22 scan
  = 254 TCP connects; is that within the devstatus poll budget?
- Is one SSH probe allowed per poll (772 ms, external effect = auth log lines) or only when kd is
  absent/first poll? Rate-limit policy needed.
- Who rotates C:\kd\out.log, and are we allowed to request rotation? (devstatus itself must not
  write C:\kd.)
- Should devstatus expose the bugcheck code/`Shutdown occurred` timestamp as first-class fields?
- Validation gap: there is currently NO live kd (host has none), so RUNNING/STOPPED/BUGCHECK rules
  can only be unit-tested against the archive fixtures cited in 2.2-2.4; a live-kd smoke test needs
  the lead's separate approval/step.
- Confirm that reading C:\kd\out.log is acceptable from the dev app (read-only reads worked in this
  sandbox) and that Windows OpenSSH path `C:\WINDOWS\System32\OpenSSH\ssh.exe` should be used
  instead of `Get-Command ssh` (which resolves to the broken Git one).

---

## 6. Addendum (2026-11-07 20:34) - follow-up fixtures requested by lead

### 6a. "Bare trailing `N: kd>` prompt means STOPPED" - CORRECTION: no clean fixture exists

FACT: exactly 3 archive logs end with a bare prompt, and in all 3 the line immediately BEFORE the
prompt is `kd exited -1`:
- C:\kd\log\out-20261104-1328.log:72 `kd exited -1`, :73 `kd> ` (last non-empty line)
- C:\kd\log\out-20261104-1403.log:153 `>>> g`, :154 `kd exited -1`, :155 `0: kd> `
- C:\kd\log\out-20261106-1658.log:178 `>>> g`, :179 `kd exited -1`, :180 `2: kd> `
HYPOTHESIS (supported by kdwrap.ps1:14-16 async OutputDataReceived handlers and kdwrap.ps1:23):
buffered kd stdout can be flushed by the event handlers AFTER the wrapper has written
`kd exited <code>`, so the trailing prompt is a post-exit flush artifact, not a live stopped state.
=> Do NOT classify KD_STOPPED from a trailing bare prompt alone; require kd process alive AND the
prompt to be followed by the output of the last `>>>` command with no later `>>> g`.
Prompt-as-STOPPED fixtures that DO exist (kd alive; next wrapper command only later):
- C:\kd\out.log:886 `>>> lm m qcpep8250; ...` -> :887 `6: kd> Browse full module list` -> output :888-891
- C:\kd\out.log:1117 `>>> .echo TLMM-BEGIN; ...` -> :1118 `0: kd> TLMM-BEGIN` -> output :1119-1125
- C:\kd\out.log:50 `>>> bc *; ...` -> :51 `kd> kd>` -> errors :51-54 (startup break, prompt present)

### 6b. `*** Fatal System Error: 0x...` followed by a successful `>>> g` - CONFIRMED, many fixtures

C:\kd\log\out-20261104-1108.log (one file, multiple sessions):
- :5773 fatal 0x00000101 -> :5904 `>>> g` -> :5905 Shutdown occurred -> :5911 `Connected to target 169.254.37.95 ...`
- :6357 fatal 0x00000101 -> :6792 `>>> g` -> :6845 `Connected to target ...`
- :6915 fatal 0x00000101 -> :7639 `>>> g` -> :7692 `Connected to target ...`
- :8108 fatal 0x0000000a -> :8469 `>>> g` -> :8522 `Connected to target ...`
- :9234 fatal 0x0000000a -> :9293 `>>> g` -> :9350 `Connected to target ...`
- :13979 fatal 0x000000c2 -> :14135 `>>> g` -> :14170 `Connected to target ...`
Shorter variant: C:\kd\log\out-20261104-1142.log:310 fatal 0x101 -> :324 `>>> .reboot` -> :326 Shutdown occurred.
FTAL FACT: after a bugcheck report the debugger kept executing wrapper commands for 1000-3500 lines
(example :6915 -> :7639), then `g` shut the target down and KD reconnected to a new boot.
Consequence: a `*** Fatal System Error`/`Bugcheck code` marker belongs to the session/boot in which it
appeared; any LATER `Shutdown occurred` + `Connected to Windows ... target at (...)`/`Connected to target`
supersedes it. Report KD_BUGCHECK only when the fatal marker is the last significant event of the
current session (after the last connection event).
Also re-confirmed for (a): the current live case has no prompt at all at the tail (ends :2184
`Waiting to reconnect...`), so neither 6a nor 6b changes the live-case verdict in section 1.9/4.1.

