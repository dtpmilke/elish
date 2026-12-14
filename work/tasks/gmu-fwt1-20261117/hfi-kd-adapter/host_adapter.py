"""Explicit real KD transport. Importing this module performs no I/O or dispatch.

Real execution requires a complete pin manifest, explicit opt-in, and a fresh
exclusive journal. Tests inject a filesystem sender; no production endpoint is
accessed by the test suite. No method continues the target.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import hashlib
import ctypes
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import threading
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("hfi_real_lifecycle", ROOT.parent / "hfi-breakpoint-local" / "lifecycle.py")
model = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = model
_spec.loader.exec_module(model)
# A private module instance: the historical injected module/file is untouched.
REAL_MODE = "REAL_KD_EXPLICIT_OPTIN"
model.MODE = REAL_MODE


def require(condition, reason):
    if not condition:
        raise model.Refusal(reason)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def windows_tick_ms():
    function = ctypes.windll.kernel32.GetTickCount64
    function.restype = ctypes.c_uint64
    return function()


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(text, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(model.Refusal("nonfinite JSON")))


def cursor(token):
    require(isinstance(token, str) and re.fullmatch(r"\d+:\d+:\d+", token), "complete generation/offset/creation cursor required")
    value = tuple(map(int, token.split(":")))
    require(value[2] > 0, "unknown log creation identity")
    return value


def kd_output_lines(raw):
    """Strip only repeated KD prompts, never input echoes or arbitrary text."""
    return [re.sub(r'^(?:\s*(?:\d+:\s*)?kd>\s*)+', '', line).strip()
            for line in raw.splitlines()]


def extension_load_command(path):
    require(isinstance(path, str) and not any(c in path for c in '\"\r\n\0;'),
            "unsafe extension load path")
    # Backslashes are escapes inside KD quoted strings. Preserve the same file.
    return '.load "' + path.replace('\\', '/') + '"'


@dataclass(frozen=True)
class Pins:
    kd_dir: str
    tools_dir: str
    extension_path: str
    extension_sha256: str
    driver_path: str
    session: str
    boot_id: int
    wrapper_pid: int
    wrapper_start_ticks: int
    kd_pid: int
    kd_start_ticks: int
    host_boot_ticks: int
    kernel_base: str
    module_base: int
    engine_identity: str
    engine_sha256: str
    engine_path: str
    sender_sha256: str
    library_sha256: str
    break_sha256: str
    probe_sha256: str

    def validate(self):
        for name in ("kd_dir", "tools_dir", "extension_path", "driver_path", "engine_path"):
            value = getattr(self, name)
            require(isinstance(value, str) and Path(value).is_absolute(), f"explicit absolute {name} required")
        require(Path(self.extension_path).name.lower() == "hfi_bridge.dll", "extension must be hfi_bridge.dll")
        for name in ("extension_sha256", "engine_sha256", "sender_sha256", "library_sha256", "break_sha256", "probe_sha256"):
            require(isinstance(getattr(self, name), str) and re.fullmatch("[0-9a-f]{64}", getattr(self, name)), f"exact {name} required")
        for name in ("boot_id", "wrapper_pid", "wrapper_start_ticks", "kd_pid", "kd_start_ticks", "host_boot_ticks"):
            require(type(getattr(self, name)) is int and getattr(self, name) > 0, f"positive {name} required")
        require(isinstance(self.session, str) and self.session == f"{self.wrapper_pid}:{self.wrapper_start_ticks}:{self.kd_pid}:{self.kd_start_ticks}", "session must bind wrapper and debugger PID/start ticks")
        require(bool(self.kernel_base) and bool(self.engine_identity), "explicit kernel and engine identities required")
        model.Identity(str(self.boot_id), self.module_base, self.session,
                       f"{self.module_base:x}:{1730296304:x}").validate()


class PowerShellSender:
    """Real dispatch uses only pinned v3 scripts, explicit KdDir and Stay mode."""
    def __init__(self, pins, *, execute=False):
        require(execute is True, "real transport requires explicit --execute")
        self.pins = pins

    def _run(self, args, timeout):
        require(math.isfinite(timeout) and timeout >= 1, "at least one second bounded dispatch required")
        # Python inherits pwsh's module path without its direct-launch cleanup.
        # Pin inbox Windows PowerShell modules only for this child process.
        env = os.environ.copy()
        ps_home = Path(env.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0"
        env["PSModulePath"] = str(ps_home / "Modules")
        try:
            completed = subprocess.run([str(ps_home / "powershell.exe"), "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", *args],
                                       capture_output=True, text=True, timeout=timeout, check=False,
                                       env=env,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired as exc:
            raise model.Refusal("sender subprocess timed out; outcome pending, no retry") from exc
        require(completed.returncode == 0,
                f"sender/probe failed (exit {completed.returncode}); outcome must be reviewed: "
                + completed.stderr.strip()[:1000])
        require(bool(completed.stdout.strip()), "sender/probe returned empty JSON; outcome must be reviewed")
        result = strict_json(completed.stdout)
        return result

    def probe(self, timeout=4.0):
        return self._run(["-File", str(ROOT / "runtime_probe.ps1"), "-KdDir", self.pins.kd_dir,
                          "-Library", str(Path(self.pins.tools_dir) / "kdv3-lib.ps1")], timeout)

    def send(self, command, timeout):
        # The subprocess bound includes queue wait: no hidden sixty-second wait.
        return self._run(["-File", str(Path(self.pins.tools_dir) / "kd-send.ps1"),
                          "-KdDir", self.pins.kd_dir, "-Command", command, "-Mode", "Stay",
                          "-TimeoutSeconds", str(max(1, math.floor(timeout))), "-LockWaitSeconds", "0"], timeout)

    def request_break(self, timeout):
        p = self.pins
        return self._run(["-File", str(ROOT / "runtime_probe.ps1"), "-KdDir", self.pins.kd_dir,
                          "-Library", str(Path(self.pins.tools_dir) / "kdv3-lib.ps1"),
                          "-BreakTimeoutSeconds", str(max(1, math.floor(timeout))),
                          "-ExpectedBootId", str(p.boot_id), "-ExpectedWrapperPid", str(p.wrapper_pid),
                          "-ExpectedWrapperStartTicks", str(p.wrapper_start_ticks), "-ExpectedKdPid", str(p.kd_pid),
                          "-ExpectedKdStartTicks", str(p.kd_start_ticks), "-ExpectedKernelBase", p.kernel_base], timeout)


class RealKdAdapter:
    max_deadline_seconds = 90.
    mode = REAL_MODE

    def __init__(self, pins: Pins, journal_dir, *, execute=False, sender=None, now=time.monotonic, tick_ms=None):
        require(execute is True, "real adapter requires explicit execution opt-in")
        pins.validate()
        self.pins, self.now = pins, now
        self.tick_ms = tick_ms or windows_tick_ms
        self.clock_source = f"windows-monotonic:{pins.host_boot_ticks}"
        # Unverified placeholder is never accepted for mutation. Initial typed
        # inspect replaces it with the native event tracker incarnation token.
        self.identity = model.Identity(str(pins.boot_id), pins.module_base, pins.session, "UNVERIFIED")
        self._module_incarnation = None
        self._owned_bp = None
        self._install_cursor = None
        self._last_hit = False
        self._last_snapshot = None
        self._lock = threading.Lock()
        self.journal = Path(journal_dir).resolve()
        require(not self.journal.exists(), "exclusive new journal directory required")
        self.journal.mkdir(parents=True, exist_ok=False)
        self.sender = sender if sender is not None else PowerShellSender(pins, execute=True)
        self.pending = False
        self.deadline = None
        self.install_cutoff = None
        self._cleanup_cutoff = None
        self._validate_files()
        self._write("manifest.json", {"mode": self.mode, "pins": asdict(pins), "clock_source": self.clock_source})

    def _write(self, name, obj):
        with (self.journal / name).open("x", encoding="utf-8") as handle:
            json.dump(obj, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())

    def _validate_files(self):
        p = self.pins
        for path, expected in ((p.extension_path, p.extension_sha256), (p.engine_path, p.engine_sha256),
                               (Path(p.tools_dir) / "kd-send.ps1", p.sender_sha256),
                               (Path(p.tools_dir) / "kdv3-lib.ps1", p.library_sha256),
                               (Path(p.tools_dir) / "kd-break.ps1", p.break_sha256),
                               (ROOT / "runtime_probe.ps1", p.probe_sha256)):
            require(digest(path) == expected, f"local executable/script pin mismatch: {path}")
        data = Path(p.driver_path).read_bytes()
        require(hashlib.sha256(data).hexdigest() == model.SIGNED_SHA256 and hashlib.sha1(data).hexdigest() == model.SIGNED_SHA1,
                "exact signed p1x disk artifact hashes required")
        require(len(data) >= 64 and data[:2] == b"MZ", "pinned driver PE required")
        pe = struct.unpack_from("<I", data, 0x3c)[0]
        require(pe + 84 <= len(data) and data[pe:pe+4] == b"PE\0\0", "driver PE bounds")
        machine, _, timestamp = struct.unpack_from("<HHI", data, pe+4)
        require(machine == 0xaa64 and timestamp == 1730296304, "driver PE identity mismatch")
        section_table = pe + 24 + struct.unpack_from("<H", data, pe+20)[0]
        for i in range(struct.unpack_from("<H", data, pe+6)[0]):
            off = section_table + 40*i
            virtual_size, rva, raw_size, raw = struct.unpack_from("<IIII", data, off+8)
            delta = model.TIMEOUT_RVA-rva
            if 0 <= delta <= min(virtual_size, raw_size)-4:
                require(data[off:off+8].rstrip(b"\0") == b"PAGE" and
                        struct.unpack_from("<I", data, raw+delta)[0] == model.TIMEOUT_OPCODE,
                        "signed disk timeout section/opcode mismatch")
                break
        else:
            raise model.Refusal("timeout RVA missing from signed driver")
        self.image_size = struct.unpack_from("<I", data, pe+24+56)[0]

    def _probe(self, timeout=4.0, *, allow_running=False, require_extension=True, read_only_pending=False):
        require(not self.pending or read_only_pending, "unresolved adapter request; no further dispatch")
        self._validate_files()
        value = self.sender.probe(self._stage_budget(timeout))
        p, s = self.pins, value["Status"]
        raw = s["Raw"]
        require(s["Verdict"] == "ok" and s["Alive"] is True and s["KdAlive"] is True,
                "fresh live runtime status required")
        require((s["BootId"], s["WrapperPid"], raw["WrapperStartTicks"], s["KdPid"], value["KdStartTicks"],
                 value["HostBootTicks"], raw["KernelBase"]) ==
                (p.boot_id, p.wrapper_pid, p.wrapper_start_ticks, p.kd_pid, p.kd_start_ticks, p.host_boot_ticks, p.kernel_base),
                "runtime session/boot/kernel identity changed")
        require(value["Pending"] is False, "harness has pending input/break/blocked state")
        require(s["EffectiveState"] in (("break", "running") if allow_running else ("break",)), "confirmed break required")
        modules = value["Modules"]
        engines = [m for m in modules if m["Name"].lower() == "dbgeng.dll"]
        require(len(engines) == 1 and engines[0]["Sha256"] == p.engine_sha256 and
                Path(engines[0]["Path"]).resolve() == Path(p.engine_path).resolve() and
                "dbgeng:" + engines[0]["Version"].split(" ")[0] == p.engine_identity,
                "actual loaded debugger engine pin mismatch")
        extensions = [m for m in modules if m["Name"].lower() == "hfi_bridge.dll"]
        if require_extension or extensions:
            require(len(extensions) == 1 and extensions[0]["Sha256"] == p.extension_sha256 and
                    Path(extensions[0]["Path"]).resolve() == Path(p.extension_path).resolve(), "actual loaded extension pin mismatch")
        cursor(value["LogPos"])
        return value

    def _context_from(self, probe):
        p = self.pins
        return model.Context(self.identity, f"kdv3:{p.session}", f"{p.session}:{p.boot_id}:{self.identity.module_incarnation}",
                             probe["Status"]["EffectiveState"] == "break", probe["Pending"],
                             p.engine_identity, p.engine_sha256, f"kdv3:{p.boot_id}:{p.kernel_base}")

    def context(self):
        probe = self._probe()
        if self._module_incarnation is None:
            owner = uuid4().hex
            bp = self._expected_bp(owner)
            request = model.Request(uuid4().hex, "inspect", owner, self._context_from(probe), bp, self.clock_source, 7.0)
            self.exchange(request)
        return self._context_from(probe)

    def _expected_bp(self, owner):
        return model.Breakpoint(17, "hardware", "execute", 4, self.pins.module_base+model.TIMEOUT_RVA,
                                True, owner, 1, 0xaa64, 0x14, 4, f".echo [HFI-TIMEOUT-STOP:{owner}]; r pc")

    def configure_deadline(self, deadline, install_cutoff):
        require(type(deadline) in (int, float) and type(install_cutoff) in (int, float)
                and math.isfinite(deadline) and math.isfinite(install_cutoff), "finite monotonic deadline required")
        if self.deadline is not None:
            require((self.deadline, self.install_cutoff) == (float(deadline), float(install_cutoff)),
                    "configured deadline cannot be changed or extended")
            return
        require(self.now() < install_cutoff < deadline and deadline-self.now() <= self.max_deadline_seconds,
                "one bounded monotonic deadline and cleanup reserve required")
        self.deadline, self.install_cutoff = float(deadline), float(install_cutoff)

    def resume_deadline(self, deadline, clock_source):
        require(self.deadline is None and clock_source == self.clock_source
                and type(deadline) in (int, float) and math.isfinite(deadline), "persisted cleanup clock/deadline mismatch")
        self.deadline = float(deadline)

    def begin_cleanup(self, timeout=15.0):
        require(self._cleanup_cutoff is None and self.deadline is not None
                and type(timeout) in (int, float) and math.isfinite(timeout) and 0 < timeout <= 15,
                "exclusive finite cleanup budget required")
        now = self.now()
        # Safe late cleanup is explicitly bounded, without changing the original
        # compliance deadline used by the lifecycle and supervisor result.
        self._cleanup_cutoff = min(self.deadline, now+timeout) if now < self.deadline else now+min(5.0, timeout)

    def end_cleanup(self):
        self._cleanup_cutoff = None

    def _stage_budget(self, requested):
        require(type(requested) in (int, float) and math.isfinite(requested) and requested >= 1,
                "finite usable stage budget required")
        cutoff = self._cleanup_cutoff if self._cleanup_cutoff is not None else self.deadline
        remaining = min(float(requested), cutoff-self.now()) if cutoff is not None else float(requested)
        require(remaining >= 1, "shared monotonic operation budget exhausted; no new dispatch")
        return remaining

    def poll_state(self):
        try:
            probe = self._probe(allow_running=True, read_only_pending=True)
            stopped = probe["Status"]["EffectiveState"] == "break"
            if stopped and not self.pending and self._module_incarnation and self._owned_bp:
                request = model.Request(uuid4().hex, "inspect", self._owned_bp.owner,
                    self._context_from(probe), self._owned_bp, self.clock_source, 7.0)
                self.exchange(request)
            at_entry = (stopped and self._last_snapshot is not None and self._owned_bp is not None
                and self._last_snapshot.pc == self.pins.module_base+model.ENTRY_RVA
                and any(model.BreakpointLifecycle._exact(bp, self._owned_bp)
                        for bp in self._last_snapshot.breakpoints if bp.id == 17))
            return dict(stopped=stopped, pending=self.pending, same_session=True,
                        same_module=self._module_incarnation is not None, hit=self._last_hit, at_entry=at_entry)
        except Exception:
            return dict(stopped=False, pending=True, same_session=False, same_module=False, hit=False, at_entry=False)

    def _raw_interval(self, start, end):
        a, b = cursor(start), cursor(end)
        require(a[0] == b[0] and a[2] == b[2] and a[1] <= b[1], "log rotation/truncation during request")
        require(b[1] - a[1] <= 16 * 1024 * 1024, "request output too large")
        path = Path(self.pins.kd_dir) / "out.log"
        generation_path = path.with_name("out.gen")
        def generation():
            if not generation_path.exists():
                return 0
            text = generation_path.read_text(encoding="utf-8-sig").strip()
            require(re.fullmatch(r"\d+", text), "raw log generation unreadable")
            return int(text)
        def identity(stat):
            birth_ns = getattr(stat, "st_birthtime_ns", stat.st_ctime_ns)
            return stat.st_dev, stat.st_ino, 621355968000000000+birth_ns//100
        require(generation() == a[0], "raw log generation changed before interval read")
        with path.open("rb") as handle:
            opened = os.fstat(handle.fileno())
            require(identity(opened)[2] == a[2] and opened.st_size >= b[1], "raw log creation/truncation changed before interval read")
            handle.seek(a[1])
            data = handle.read(b[1] - a[1])
            require(identity(os.fstat(handle.fileno())) == identity(opened), "raw interval file identity changed")
        require(identity(path.stat()) == identity(opened) and generation() == a[0], "raw log replaced/rotated during interval read")
        require(len(data) == b[1] - a[1], "raw interval incomplete")
        return data.decode("utf-8", errors="strict")

    def _confirmed(self, result, pre, post):
        require(isinstance(result, dict) and result.get("ExitCode") == 0 and result.get("State") == "acknowledged"
                and result.get("Consumed") is True and result.get("TargetState") == "break"
                and result.get("BootId") == self.pins.boot_id and not result.get("Errors"), "sender did not confirm synchronous consumed stopped ACK")
        require(re.fullmatch(r"[0-9a-f]{32}", str(result.get("RequestId", ""))), "exact sender request ID required")
        ack = result.get("Ack")
        require(ack == f'__KD_ACK_{result["RequestId"]}_END__', "request-bound sender ACK missing")
        a, b, c, d = map(cursor, (pre["LogPos"], result["LogPos"], result["LogPosEnd"], post["LogPos"]))
        require(a[0] == b[0] == c[0] == d[0] and a[2] == b[2] == c[2] == d[2] and
                a[1] <= b[1] <= c[1] <= d[1], "ACK cursor outside unrotated runtime interval")
        raw = self._raw_interval(result["LogPos"], result["LogPosEnd"])
        # Exact output after optional KD prompts; input echoes remain ineligible.
        require(kd_output_lines(raw).count(ack) == 1, "ACK must be one standalone raw output line")
        return raw

    def bootstrap(self, timeout=8.0):
        require(self._lock.acquire(blocking=False), "concurrent adapter operation")
        try:
            pre = self._probe(require_extension=False)
            require(not any(m["Name"].lower() == "hfi_bridge.dll" for m in pre["Modules"]), "extension already loaded; bootstrap refuses reload")
            require('"' not in self.pins.extension_path and '\n' not in self.pins.extension_path and ';' not in self.pins.extension_path,
                    "unsafe extension load path")
            self.pending = True
            nonce = uuid4().hex
            self._write(f"{nonce}-load-pending.json", {"operation": "load", "start": self.now()})
            result = self.sender.send(extension_load_command(self.pins.extension_path), self._stage_budget(timeout))
            self.pending = False
            post = self._probe()
            self._confirmed(result, pre, post)
            self._write(f"{nonce}-load-confirmed.json", result)
            return self._context_from(post)
        except Exception:
            self.pending = True
            raise
        finally:
            self._lock.release()

    def request_break(self, timeout):
        require(self._lock.acquire(blocking=False), "concurrent adapter operation")
        try:
            pre = self._probe(allow_running=True)
            if pre["Status"]["EffectiveState"] == "break":
                return self._context_from(pre)
            self.pending = True
            nonce = uuid4().hex
            self._write(f"{nonce}-break-pending.json", {"start": self.now(), "timeout": timeout})
            result = self.sender.request_break(self._stage_budget(timeout))
            require(result.get("ExitCode") == 0 and result.get("Code") in ("ok", "already_break"), "break request unconfirmed")
            self.pending = False
            post = self._probe()
            self._write(f"{nonce}-break-confirmed.json", result)
            return self._context_from(post)
        except Exception:
            self.pending = True
            raise
        finally:
            self._lock.release()

    def _snapshot(self, value):
        require(isinstance(value, dict), "typed snapshot required")
        require(value.get("consumed", []) == [], "bridge must not infer one-shot consumption from absence")
        snapshot = model.Snapshot(value["pc"], value["timeout_opcode"], value["free_execution_slots"],
                                  tuple(model.Breakpoint(**bp) for bp in value["breakpoints"]), ())
        model.BreakpointLifecycle._snapshot(snapshot)
        return snapshot

    def exchange(self, request):
        require(self._lock.acquire(blocking=False), "concurrent adapter operation")
        started = self.now()
        try:
            require(request.operation in ("inspect", "install", "clear"), "unsupported operation")
            require(request.operation == "inspect" or self._module_incarnation is not None,
                    "native event-tracked module incarnation must be established before mutation")
            require(request.clock_source == self.clock_source and math.isfinite(request.max_interval) and request.max_interval >= 1,
                    "same monotonic source and usable bounded interval required")
            for value in (request.request_id, request.owner):
                require(re.fullmatch(r"[0-9a-f]{32}", value), "strict request nonce/owner required")
            pre = self._probe(timeout=min(4.0, request.max_interval))
            require(self._context_from(pre) == request.context, "request context changed")
            bound = self._stage_budget(min(request.max_interval, 7.0))
            # bound below is relative to exchange start, while stage_budget
            # subtracts all elapsed context/probe work from the shared cutoff.
            bound = min(request.max_interval, 7.0, bound+self.now()-started)
            if request.operation == "install":
                require(self.install_cutoff is not None, "real install requires configured controller deadline")
                bound = min(bound, self.install_cutoff-started)
            verify_reserve = 2.0 if request.operation == "clear" else 0.0
            send_remaining = bound - (self.now() - started) - verify_reserve
            require(send_remaining >= 1, "request budget exhausted before send")
            native_ms = min(5000, math.floor(send_remaining * 1000)-32)
            require(native_ms > 0, "native mutation deadline exhausted")
            absolute_tick_deadline = int(self.tick_ms()) + native_ms
            command = (f"!hfi_bridge.hfi {request.operation} req={request.request_id} owner={request.owner} "
                       f"base={self.pins.module_base:x} entry={self.pins.module_base+model.ENTRY_RVA:x} "
                       f"timestamp={1730296304:x} imagesize={self.image_size:x} "
                       f"session={self.pins.session.encode().hex()} boot={str(self.pins.boot_id).encode().hex()} "
                       f"maxms={native_ms:x} deadline={absolute_tick_deadline:x} "
                       f"epoch={self._module_incarnation or '0'} version=1")
            self._write(f"{request.request_id}-pending.json", {"request": asdict(request), "command": command, "started": started})
            self.pending = True
            remaining = bound - (self.now() - started) - verify_reserve
            require(remaining >= 1, "request budget exhausted before send")
            result = self.sender.send(command, self._stage_budget(remaining))
            if request.operation == "clear":
                self._write(f"{request.request_id}-sender.json", result)
            self.pending = False
            remaining = bound - (self.now() - started)
            require(remaining >= 1, "request budget exhausted before runtime verification")
            post = self._probe(timeout=min(4.0, remaining))
            raw = self._confirmed(result, pre, post)
            lines = [line for line in kd_output_lines(raw) if line.startswith("HFI_BRIDGE_JSON:")]
            require(len(lines) == 1, "one anchored bridge JSON output required; echoes are not receipts")
            bridge = strict_json(lines[0][len("HFI_BRIDGE_JSON:"):])
            require(bridge.get("schema") == "hfi-kd-bridge-v1" and bridge.get("request_nonce") == request.request_id
                    and bridge.get("operation") == request.operation and bridge.get("owner") == request.owner, "bridge receipt identity mismatch")
            require(bridge.get("ok") is True and bridge.get("hr") == 0,
                    f"bridge receipt identity/status mismatch: {bridge.get('error')} (hr={bridge.get('hr')})")
            require(bridge.get("session_assertion") == self.pins.session.encode().hex()
                    and bridge.get("boot_assertion") == str(self.pins.boot_id).encode().hex(), "bridge host assertion mismatch")
            require(bridge.get("mutation") == {"inspect": "none", "install": "installed", "clear": "cleared"}[request.operation],
                    "bridge mutation disposition mismatch")
            incarnation = self._validate_facts(bridge["facts"])
            before, after = self._snapshot(bridge["before"]), self._snapshot(bridge["after"])
            after = self._consumption_proof(after, bridge["facts"], request, post["LogPos"])
            finished = self.now()
            post_context = self._context_from(post)
            require(post_context == request.context and 0 <= finished-started <= request.max_interval,
                    "runtime changed or monotonic request bound exceeded")
            self._write(f"{request.request_id}-confirmed.json", {"sender": result, "bridge": bridge, "finished": finished,
                "post_context": asdict(post_context)})
            self._last_snapshot = after
            if self._module_incarnation is None:
                self._module_incarnation = incarnation
                self.identity = replace(self.identity, module_incarnation=incarnation)
            if request.operation == "install":
                self._owned_bp, self._install_cursor = request.breakpoint, result["LogPos"]
                self._write("owned-event-baseline.json", {"breakpoint": asdict(self._owned_bp),
                    "install_cursor": self._install_cursor, "module_incarnation": incarnation})
            return model.Receipt(model.Ack(request.request_id, request.operation, request.owner, request.context,
                                           request.clock_source, request.max_interval, started, finished, "confirmed"),
                                 after, before if request.operation != "inspect" else None,
                                 post_context if request.operation == "clear" else None)
        except Exception:
            # Once a send could have occurred, uncertainty remains durable/HOLD.
            if (self.journal / f"{request.request_id}-pending.json").exists():
                self.pending = True
            raise
        finally:
            self._lock.release()

    def _validate_facts(self, facts):
        require(isinstance(facts, dict) and facts.get("module_base") == self.pins.module_base
                and facts.get("pe_timestamp") == 1730296304 and facts.get("image_size") == self.image_size
                and facts.get("machine") == "ARM64" and facts.get("module_name") == "qcdxkm8250"
                and facts.get("entry_rva") == model.ENTRY_RVA and facts.get("execution_status") == 6
                and facts.get("debuggee_type") == 1 and facts.get("debuggee_qualifier") == 0,
                "typed target PE/module/kernel/break facts mismatch")
        incarnation = facts.get("module_incarnation")
        require(facts.get("module_epoch_verified") is True and isinstance(incarnation, str)
                and re.fullmatch(r"[0-9a-f]{1,128}", incarnation) and incarnation != "0",
                "native event-tracked module incarnation unverified")
        require(self._module_incarnation in (None, incarnation), "module unload/reload/session epoch changed")
        return incarnation

    def _consumption_proof(self, snapshot, facts, request, end_cursor):
        if not self._owned_bp or request.operation != "inspect" or any(bp.id == 17 for bp in snapshot.breakpoints):
            return snapshot
        if (facts.get("hit_confirmed") is not True or facts.get("hit_owner") != self._owned_bp.owner
                or snapshot.timeout_opcode != model.TIMEOUT_OPCODE
                or snapshot.pc != self.pins.module_base+model.TIMEOUT_RVA or facts.get("w23") != 0x102):
            return snapshot
        raw = self._raw_interval(self._install_cursor, end_cursor)
        marker = f"[HFI-TIMEOUT-STOP:{self._owned_bp.owner}]"
        require(kd_output_lines(raw).count(marker) == 1,
                "exact one-shot hit marker after installation baseline missing or ambiguous")
        require(model.BreakpointLifecycle._exact(self._owned_bp, request.breakpoint), "hit ownership mismatch")
        self._last_hit = True
        return replace(snapshot, consumed=(self._owned_bp,))


class RealBreakpointLifecycle(model.BreakpointLifecycle):
    def _install_opcode_ok(self, opcode):
        # The pinned native bridge emits null only for zero-byte ERROR_READ_FAULT.
        # At entry it also verifies the resident instruction and target PE identity.
        return opcode is None or super()._install_opcode_ok(opcode)

    def __init__(self, **kwargs):
        adapter = kwargs["transport"]
        require(isinstance(adapter, RealKdAdapter), "real lifecycle requires explicit real adapter")
        kwargs["identity"] = adapter.context().identity
        super().__init__(**kwargs)
        if self.store.path.exists():
            record = self.store.read()
            baseline = record.get("real_event_baseline")
            if baseline:
                require(record.get("identity") == asdict(adapter.identity)
                        and baseline.get("module_incarnation") == adapter.identity.module_incarnation,
                        "persisted event baseline incarnation mismatch")
                adapter._owned_bp = model.Breakpoint(**record["breakpoint"])
                adapter._install_cursor = baseline["install_cursor"]
                cursor(adapter._install_cursor)

    def install(self):
        result = super().install()
        if result.status == "INSTALLED":
            try:
                with self.store.lock():
                    record = self.store.read()
                    require(record.get("state") == "installed", "intent changed before event baseline persistence")
                    record["real_event_baseline"] = {"install_cursor": self.transport._install_cursor,
                                                    "module_incarnation": self.identity.module_incarnation}
                    self.store.update(record)
            except Exception as exc:
                return model.Result("HOLD", "owned install confirmed but event baseline persistence failed: "+str(exc), "installed")
            return model.Result("INSTALLED", "real typed receipt verified; target remains stopped", result.state)
        return result

    def installation_blueprint(self, owner):
        proposal = super().installation_blueprint(owner)
        proposal.update(mode=REAL_MODE, adapter="PINNED_NATIVE_TYPED_BRIDGE", execution="EXPLICIT_OPTIN_STAY_STOPPED")
        return proposal
