"""INJECTED_ONLY_NOTLIVE: local lifecycle model; deliberately no debugger adapter.

The injected transport must provide structured facts, never parsed `bl` text.
ACK timestamps use the *same* injected monotonic source as EpochClock. Tests
simulate that contract; they do not certify any engine or hardware behavior.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Callable, Protocol
from uuid import uuid4

MODE = "INJECTED_ONLY_NOTLIVE"
SIGNED_SHA256 = "00c52ca3325deba86d59d3c76eb35e342872a5ccae65a4576801c991c670e507"
SIGNED_SHA1 = "1e2bea090aa2bfaa3925cdaae9d50b048a19b931"
ENTRY_RVA = 0x1335F0
TIMEOUT_RVA = 0x2BEC5C
TIMEOUT_OPCODE = 0x90FFF468
BP_ID = 17
# Populated below with the reviewed exact-engine canonical Size4 evidence.
# Unit tests additionally patch this tuple with a SIMULATED record.
ACCEPTED_SIZE_EVIDENCE: tuple = ()


class Refusal(Exception):
    pass


@dataclass(frozen=True)
class Identity:
    boot_id: str
    module_base: int
    debugger_session: str
    module_incarnation: str
    module: str = "qcdxkm8250"
    machine: str = "ARM64"
    signed_sha256: str = SIGNED_SHA256
    signed_sha1: str = SIGNED_SHA1
    pe_timestamp: int = 1730296304

    def validate(self):
        if (not isinstance(self.boot_id, str) or not self.boot_id.strip()
                or not isinstance(self.debugger_session, str) or not self.debugger_session
                or not isinstance(self.module_incarnation, str) or not self.module_incarnation
                or type(self.module_base) is not int
                or not 0xFFFF800000000000 <= self.module_base <= 0xFFFFFFFFFFC00000
                or self.module_base % 0x1000
                or self.module != "qcdxkm8250" or self.machine != "ARM64"
                or self.signed_sha256 != SIGNED_SHA256
                or self.signed_sha1 != SIGNED_SHA1 or self.pe_timestamp != 1730296304):
            raise Refusal("exact signed p1x/module/machine/boot identity required")


@dataclass(frozen=True)
class Context:
    identity: Identity
    epoch_source: str
    epoch: str
    stopped: bool
    pending: bool
    engine_identity: str
    engine_sha256: str
    kernel_identity: str

    def validate(self, identity: Identity):
        if (self.identity != identity or self.stopped is not True or self.pending is not False
                or not self.epoch_source or not self.epoch
                or not self.engine_identity or not self.kernel_identity
                or not isinstance(self.engine_sha256, str) or len(self.engine_sha256) != 64):
            raise Refusal("same identity, confirmed break/noPending and source epoch required")


@dataclass(frozen=True)
class SizeEvidence:
    # No verified default; caller must explicitly supply reviewed provenance.
    verified: bool = False
    size: int | None = None
    engine_identity: str = ""
    kernel_identity: str = ""
    machine: str = "ARM64"
    provenance: str = ""
    accepted_by_review: bool = False
    engine_sha256: str = ""
    artifact_sha256: str = ""
    validator_location: str = ""
    validated_access: str = ""
    validation_level: str = ""

    def validate(self, context: Context):
        if (self not in ACCEPTED_SIZE_EVIDENCE
                or self.verified is not True or self.accepted_by_review is not True
                or type(self.size) is not int or self.size <= 0
                or self.machine != "ARM64" or not self.provenance.strip()
                or self.engine_identity != context.engine_identity
                or self.engine_sha256 != context.engine_sha256
                or len(self.artifact_sha256) != 64 or not self.validator_location
                or self.validated_access != "execute"
                or self.validation_level not in ("ENGINE_VALIDATED", "HARDWARE_TESTED", "SIMULATED")
                or (self.validation_level == "ENGINE_VALIDATED"
                    and self.kernel_identity != "NOT_VALIDATED_LOCAL_DUMP")
                or (self.validation_level != "ENGINE_VALIDATED"
                    and self.kernel_identity != context.kernel_identity)):
            raise Refusal("ARM64 execution Size UNVERIFIED for exact engine/kernel; no fallback")
        if self.validation_level == "ENGINE_VALIDATED":
            load_reviewed_size_evidence()


ENGINE_SIZE4_EVIDENCE = SizeEvidence(
    verified=True, size=4,
    engine_identity="dbgeng:10.0.29661.1004",
    kernel_identity="NOT_VALIDATED_LOCAL_DUMP", machine="ARM64",
    provenance="engine-evidence/size-evidence.json", accepted_by_review=True,
    engine_sha256="ad50a89dea9ec578a2db92273eccd6cd96f068a63e0b7b9fe8b9d74fdd73707b",
    artifact_sha256="a2cb35862fc8f76ad21989f2d1d8fdc203831cb4779ecbb36cdd800aa5da3a46",
    validator_location="dbgeng.dll RVA0x119390 (SetDataParameters RVA0x118b80)",
    validated_access="execute", validation_level="ENGINE_VALIDATED")
ACCEPTED_SIZE_EVIDENCE = (ENGINE_SIZE4_EVIDENCE,)


def load_reviewed_size_evidence(path: Path | str | None = None):
    """Read local proof only; SHA pins the reviewed schema and its source hashes.

    This proves canonical API parameters for an exact engine. It explicitly
    does not prove ba parser acceptance, a target kernel, or hardware arming.
    """
    proof = Path(path) if path is not None else Path(__file__).parent / ENGINE_SIZE4_EVIDENCE.provenance
    try:
        data = proof.read_bytes()
    except OSError as exc:
        raise Refusal("reviewed engine Size evidence file unavailable") from exc
    if hashlib.sha256(data).hexdigest() != ENGINE_SIZE4_EVIDENCE.artifact_sha256:
        raise Refusal("reviewed engine Size evidence artifact digest mismatch")
    return ENGINE_SIZE4_EVIDENCE


@dataclass(frozen=True)
class Breakpoint:
    id: int
    kind: str
    access: str
    size: int
    address: int
    one_shot: bool
    owner: str
    engine_type: int  # DEBUG_BREAKPOINT_DATA=1, from GetType
    processor_type: int  # IMAGE_FILE_MACHINE_ARM64=0xAA64, from GetType
    flags: int  # ENABLED=4 | ONE_SHOT=0x10, from GetFlags
    data_access: int  # DEBUG_BREAK_EXECUTE=4, from GetDataParameters
    command_string: str  # GetCommand readback; always stop-only


@dataclass(frozen=True)
class Snapshot:
    pc: int
    timeout_opcode: int | None
    free_execution_slots: int
    breakpoints: tuple[Breakpoint, ...]
    # Absence alone never proves consumption. This must identify the exact
    # previously installed object, with confirmed one-shot-consumption event.
    consumed: tuple[Breakpoint, ...] = ()


@dataclass(frozen=True)
class Request:
    request_id: str
    operation: str
    owner: str
    context: Context
    breakpoint: Breakpoint
    clock_source: str
    max_interval: float


@dataclass(frozen=True)
class Ack:
    request_id: str
    operation: str
    owner: str
    context: Context
    clock_source: str
    max_interval: float
    started: float
    finished: float
    disposition: str


@dataclass(frozen=True)
class Receipt:
    ack: Ack
    snapshot: Snapshot
    checked_before: Snapshot | None = None
    verified_clear_context: Context | None = None


class InjectedTransport(Protocol):
    """Simulation boundary; no real adapter is provided or validated.

    Each mutating exchange MUST atomically recheck context and inventory before
    mutation: install only at current entry PC with fingerprint, vacant ID17 and
    free execution slot; clear only exact requested owned object. It must refuse
    on changes, never touch a replacement, and return checked_before plus exact
    postcondition. It MUST enforce max_interval using request.clock_source and
    return confirmed ACK only on completed synchronous operation. No g, retry,
    fallback, background request, wildcard clear, or implicit rearm is permitted.
    """
    mode: str

    def exchange(self, request: Request) -> Receipt: ...


class EpochClock:
    def __init__(self, source_id: Callable[[], str], now: Callable[[], float]):
        self.source_id = source_id
        self.now = now
        self._source = None
        self._last = None

    def read(self):
        try:
            source, value = self.source_id(), self.now()
        except Exception as exc:
            raise Refusal("monotonic clock callback failed") from exc
        if (not isinstance(source, str) or not source or type(value) not in (int, float)
                or not math.isfinite(value) or value < 0
                or (self._source is not None and source != self._source)
                or (self._last is not None and value < self._last)):
            raise Refusal("monotonic clock identity/change/rollback failure")
        self._source, self._last = source, value
        return source, float(value)


class FileStore:
    """Durable exclusive intent and operation lock, on local files only.

    Existing intent refuses a new install forever, including after cleanup.
    Crash-left operation locks intentionally require manual local review.
    """
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.name + ".lock")

    @contextmanager
    def lock(self):
        try:
            handle = self.lock_path.open("x", encoding="utf-8")
        except FileExistsError as exc:
            raise Refusal("exclusive operation lock exists; review required") from exc
        try:
            handle.write(MODE)
            handle.flush()
            os.fsync(handle.fileno())
            yield
        finally:
            handle.close()
            self.lock_path.unlink()

    def read(self):
        with self.path.open(encoding="utf-8") as handle:
            return json.load(handle)

    def create(self, record):
        with self.path.open("x", encoding="utf-8") as handle:
            json.dump(record, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())

    def update(self, record):
        temporary = self.path.with_name(self.path.name + ".update-" + uuid4().hex)
        try:
            with temporary.open("x", encoding="utf-8") as handle:
                json.dump(record, handle, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        finally:
            temporary.unlink(missing_ok=True)


@dataclass(frozen=True)
class Result:
    status: str
    reason: str
    state: str | None = None


class BreakpointLifecycle:
    max_deadline_seconds = 90.

    def installation_deadline(self, start):
        return start + self.deadline_seconds

    def __init__(self, *, store: FileStore, transport: InjectedTransport,
                 clock: EpochClock, identity: Identity,
                 context: Callable[[], Context], evidence: SizeEvidence = SizeEvidence(),
                 deadline_seconds: float = 90.0):
        self.store, self.transport, self.clock = store, transport, clock
        self.identity, self.context_callback, self.evidence = identity, context, evidence
        self.deadline_seconds = deadline_seconds

    def _context(self):
        self.identity.validate()
        if getattr(self.transport, "mode", None) != MODE:
            raise Refusal("only explicit injected test transport is supported")
        try:
            context = self.context_callback()
        except Exception as exc:
            raise Refusal(f"source epoch/context callback failed: {exc}") from exc
        if not isinstance(context, Context):
            raise Refusal("structured source context required")
        context.validate(self.identity)
        return context

    def _exchange(self, operation, owner, bp, context, clock_source, max_interval,
                  install_deadline=None):
        # This contract is deliberately unusable with a fire-and-forget sender.
        if self._context() != context:
            raise Refusal("source epoch changed before request")
        source, before = self.clock.read()
        if source != clock_source:
            raise Refusal("persisted monotonic source mismatch")
        if install_deadline is not None:
            remaining = install_deadline - before
            if remaining <= 0:
                raise Refusal("deadline reached before mutation dispatch; intent retained")
            max_interval = min(max_interval, remaining)
        request = Request(uuid4().hex, operation, owner, context, bp, source, max_interval)
        receipt = self.transport.exchange(request)
        source_after, after = self.clock.read()
        # The real sender already probed the stopped target after clear. Use
        # that request-bound observation; a second probe can exhaust the
        # cleanup budget after a successful and verified removal.
        if operation == "clear" and isinstance(receipt, Receipt) and receipt.verified_clear_context is not None:
            post_context = receipt.verified_clear_context
        else:
            post_context = self._context()
        if post_context != context:
            raise Refusal("source epoch changed during request")
        if not isinstance(receipt, Receipt) or not isinstance(receipt.ack, Ack):
            raise Refusal("exact structured ACK missing")
        ack = receipt.ack
        if (ack.request_id != request.request_id or ack.operation != operation
                or ack.owner != owner or ack.context != context
                or ack.clock_source != source or source_after != source
                or type(ack.max_interval) not in (int, float)
                or ack.max_interval != max_interval
                or type(ack.started) not in (int, float)
                or type(ack.finished) not in (int, float)
                or not math.isfinite(ack.started) or not math.isfinite(ack.finished)
                or not before <= ack.started <= ack.finished <= after
                or ack.finished - ack.started > max_interval
                or after - before > max_interval
                or ack.disposition != "confirmed"
                or not isinstance(receipt.snapshot, Snapshot)):
            raise Refusal("ACK identity/confirmation/bounded interval mismatch")
        self._snapshot(receipt.snapshot)
        if operation in ("install", "clear"):
            checked = receipt.checked_before
            if not isinstance(checked, Snapshot):
                raise Refusal("atomic compare-before-mutate receipt missing")
            self._snapshot(checked)
            actual = [item for item in checked.breakpoints if item.id == BP_ID]
            if operation == "install":
                if (actual or checked.free_execution_slots < 1
                        or checked.pc != self.identity.module_base + ENTRY_RVA
                        or not self._install_opcode_ok(checked.timeout_opcode)):
                    raise Refusal("atomic install preconditions not confirmed")
            elif len(actual) != 1 or not self._exact(actual[0], bp):
                raise Refusal("atomic clear ownership precondition not confirmed")
            unrelated_before = {item.id: item for item in checked.breakpoints if item.id != BP_ID}
            unrelated_after = {item.id: item for item in receipt.snapshot.breakpoints if item.id != BP_ID}
            if unrelated_before != unrelated_after:
                raise Refusal("adapter changed unrelated breakpoint objects; mutation outcome HOLD")
        return receipt.snapshot, after

    @staticmethod
    def _snapshot(snapshot):
        if (type(snapshot.free_execution_slots) is not int
                or snapshot.free_execution_slots < 0 or snapshot.free_execution_slots > 2
                or not isinstance(snapshot.breakpoints, tuple)
                or not isinstance(snapshot.consumed, tuple)
                or any(not isinstance(bp, Breakpoint) for bp in snapshot.breakpoints + snapshot.consumed)
                or len({bp.id for bp in snapshot.breakpoints}) != len(snapshot.breakpoints)):
            raise Refusal("invalid structured breakpoint/ARM64 slot inventory")
        for bp in snapshot.breakpoints + snapshot.consumed:
            if (type(bp.id) is not int or bp.id < 0 or type(bp.engine_type) is not int
                    or type(bp.processor_type) is not int or type(bp.flags) is not int
                    or type(bp.data_access) is not int or type(bp.size) is not int
                    or type(bp.address) is not int or type(bp.one_shot) is not bool
                    or not isinstance(bp.command_string, str)):
                raise Refusal("required raw typed breakpoint evidence missing")
        enabled_execution = sum(bp.engine_type == 1 and bool(bp.data_access & 4)
                                and bool(bp.flags & 4) for bp in snapshot.breakpoints)
        if enabled_execution + snapshot.free_execution_slots > 2:
            raise Refusal("contradictory ARM64 execution slot inventory")

    @staticmethod
    def _exact(actual, expected):
        # Explicit type checks prevent True == 1 from accepting malformed facts.
        return (actual == expected and type(actual.id) is int
                and type(actual.size) is int and type(actual.address) is int
                and actual.one_shot is True and type(actual.engine_type) is int
                and actual.engine_type == 1 and type(actual.processor_type) is int
                and actual.processor_type == 0xAA64 and type(actual.flags) is int
                and actual.flags == 0x14 and type(actual.data_access) is int
                and actual.data_access == 4)

    def _expected_bp(self, owner, size):
        return Breakpoint(BP_ID, "hardware", "execute", size,
                          self.identity.module_base + TIMEOUT_RVA, True, owner,
                          1, 0xAA64, 0x14, 4,
                          f".echo [HFI-TIMEOUT-STOP:{owner}]; r pc")

    def _install_opcode_ok(self, opcode):
        return opcode == TIMEOUT_OPCODE

    def installation_blueprint(self, owner: str):
        """Return an inert proposal, never a sender or command execution path.

        API Size evidence does not prove text-command parser acceptance. The
        typed breakpoint request/readback is authoritative for this model.
        """
        context = self._context()
        self.evidence.validate(context)
        if len(owner) != 32 or any(c not in "0123456789abcdef" for c in owner):
            raise Refusal("exclusive ownership marker must be 32 lowercase hex digits")
        bp = self._expected_bp(owner, self.evidence.size)
        return dict(mode=MODE, adapter="NOT_IMPLEMENTED", execution="INERT_PROPOSAL_ONLY",
                    typed_breakpoint=asdict(bp), text_parser="UNCONFIRMED",
                    proposed_command=f'ba17 e {bp.size} /1 {bp.address:#x} "{bp.command_string}"',
                    hit_behavior="STOP_ONLY_NO_CONTINUE_NO_SEQUENCE_FILTER")

    def install(self):
        """Attempt once. Any uncertainty after intent leaves install_pending/HOLD."""
        record = None
        try:
            with self.store.lock():
                if self.store.path.exists():
                    raise Refusal("persistent intent exists; never auto-rearm/retry")
                context = self._context()
                self.evidence.validate(context)
                if (type(self.deadline_seconds) not in (int, float)
                        or not math.isfinite(self.deadline_seconds)
                        or not 0 < self.deadline_seconds <= self.max_deadline_seconds):
                    raise Refusal(f"deadline must be finite, positive and <={self.max_deadline_seconds:g} seconds")
                source, start = self.clock.read()
                deadline = self.installation_deadline(start)
                owner = uuid4().hex
                bp = self._expected_bp(owner, self.evidence.size)
                snapshot, now = self._exchange("inspect", owner, bp, context, source,
                                               self.deadline_seconds)
                if snapshot.pc != self.identity.module_base + ENTRY_RVA:
                    raise Refusal("install requires known current module-entry stop")
                if not self._install_opcode_ok(snapshot.timeout_opcode):
                    raise Refusal("resolved PAGE timeout instruction fingerprint mismatch")
                if any(item.id == BP_ID for item in snapshot.breakpoints):
                    raise Refusal("ID17 collision; foreign breakpoint will not be cleared")
                if snapshot.free_execution_slots < 1:
                    raise Refusal("no proven free ARM64 execution slot")
                if now >= deadline:
                    raise Refusal("deadline reached before install")
                record = dict(schema=1, mode=MODE, state="install_pending", owner=owner,
                              identity=asdict(self.identity), breakpoint=asdict(bp),
                              clock_source=source, start=start, deadline=deadline,
                              epoch_source=context.epoch_source,
                              engine_identity=context.engine_identity,
                              engine_sha256=context.engine_sha256,
                              kernel_identity=context.kernel_identity,
                              size_evidence=asdict(self.evidence))
                record["installation_blueprint"] = self.installation_blueprint(owner)
                # Durable intent precedes the first potentially mutating exchange.
                self.store.create(record)
                remaining = deadline - now
                snapshot, now = self._exchange("install", owner, bp, context, source, remaining,
                                               install_deadline=deadline)
                actual = [item for item in snapshot.breakpoints if item.id == BP_ID]
                if len(actual) != 1 or not self._exact(actual[0], bp):
                    raise Refusal("installed breakpoint parameters/ownership not exact")
                if now > deadline:
                    raise Refusal("deadline exceeded during install; owned cleanup required")
                record["state"] = "installed"
                self.store.update(record)
                return Result("INSTALLED", "injected receipt verified; no continue issued", "installed")
        except Exception as exc:
            return Result("HOLD", str(exc), record["state"] if record else None)

    def _record(self):
        record = self.store.read()
        if (record.get("schema") != 1 or record.get("mode") != MODE
                or record.get("identity") != asdict(self.identity)
                or record.get("state") not in ("install_pending", "installed", "cleared", "consumed")
                or not isinstance(record.get("owner"), str) or not record["owner"]):
            raise Refusal("persistent intent identity/schema/state mismatch")
        bp = Breakpoint(**record["breakpoint"])
        expected = self._expected_bp(record["owner"], bp.size)
        evidence = SizeEvidence(**record["size_evidence"])
        if not self._exact(bp, expected) or bp.size != evidence.size:
            raise Refusal("persistent breakpoint specification mismatch")
        for key in ("start", "deadline"):
            if type(record.get(key)) not in (int, float) or not math.isfinite(record[key]):
                raise Refusal("persistent deadline malformed")
        if not 0 < record["deadline"] - record["start"] <= self.max_deadline_seconds:
            raise Refusal("persistent deadline outside bounded interval")
        return record, bp

    def cleanup(self):
        """Inspect pending or installed ownership; clear only exact owned17.

        Expiration does not prevent a safe owned clear. Such cleanup still
        returns HOLD, recording cleared/consumed without claiming timeliness.
        """
        record = None
        try:
            with self.store.lock():
                context = self._context()
                record, bp = self._record()
                if (record["epoch_source"] != context.epoch_source
                        or record["engine_identity"] != context.engine_identity
                        or record["engine_sha256"] != context.engine_sha256
                        or record["kernel_identity"] != context.kernel_identity):
                    raise Refusal("persistent source/engine/kernel identity mismatch")
                SizeEvidence(**record["size_evidence"]).validate(context)
                source, now = self.clock.read()
                if source != record["clock_source"] or now < record["start"]:
                    raise Refusal("persistent monotonic clock identity/rollback failure")
                if record["state"] in ("cleared", "consumed"):
                    return Result("HOLD", "terminal intent; no retry or new mutation", record["state"])
                # Bounded cleanup remains possible when the installation deadline
                # expired. It never resets the original compliance deadline.
                remaining = record["deadline"] - now
                bound = min(5.0, remaining) if remaining > 0 else 5.0
                snapshot, now = self._exchange("inspect", record["owner"], bp, context, source, bound)
                actual = [item for item in snapshot.breakpoints if item.id == BP_ID]
                if actual:
                    if len(actual) != 1 or not self._exact(actual[0], bp):
                        raise Refusal("foreign or mismatched ID17; never clear")
                    remaining = record["deadline"] - now
                    bound = min(7.0, remaining) if remaining > 0 else 5.0
                    snapshot, now = self._exchange("clear", record["owner"], bp, context, source, bound)
                    if any(item.id == BP_ID for item in snapshot.breakpoints):
                        raise Refusal("owned clear not independently confirmed absent")
                    record["state"] = "cleared"
                elif any(self._exact(item, bp) for item in snapshot.consumed):
                    record["state"] = "consumed"
                else:
                    raise Refusal("ID17 absent without exact owned one-shot consumption proof")
                record["completed"] = now
                record["deadline_met"] = now <= record["deadline"]
                self.store.update(record)
                if not record["deadline_met"]:
                    return Result("HOLD", "deadline exceeded; safe owned cleanup confirmed", record["state"])
                return Result(record["state"].upper(), "exact owned cleanup confirmed", record["state"])
        except Exception as exc:
            return Result("HOLD", str(exc), record["state"] if record else None)
