"""Pure injected simulations. No debugger process, device or sender is used."""
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import lifecycle as model
from lifecycle import (Ack, Breakpoint, BreakpointLifecycle, Context, EpochClock,
                       FileStore, Identity, Receipt, Refusal, SizeEvidence, Snapshot)


class FakeClock:
    value = 100.0
    source = "test-process-monotonic-1"

    def now(self):
        return self.value

    def identity(self):
        return self.source


class SimulatedTransport:
    mode = model.MODE

    def __init__(self, context, clock, journal):
        self.context, self.clock, self.journal = context, clock, journal
        self.breakpoints = ()
        self.consumed = ()
        self.slots = 2
        self.calls = []
        self.hook = None
        self.fail_after_install = False
        self.no_ack = False
        self.bad_ack = None
        self.wrong_bp = None
        self.omit_checked_before = False
        self.remove_unrelated_on = None
        self.duration = {}

    def snapshot(self):
        return Snapshot(self.context.identity.module_base + model.ENTRY_RVA,
                        model.TIMEOUT_OPCODE, self.slots, self.breakpoints, self.consumed)

    def exchange(self, request):
        self.calls.append(request.operation)
        if self.hook:
            self.hook(request)
        if request.context != self.context:
            raise Refusal("simulated atomic context mismatch")
        before = self.snapshot()
        if request.operation == "install":
            # Assert durable intent exists *before* any simulated mutation.
            intent = json.loads(self.journal.read_text())
            assert intent["state"] == "install_pending"
            assert intent["owner"] == request.owner
            if any(bp.id == model.BP_ID for bp in self.breakpoints) or self.slots < 1:
                raise Refusal("simulated atomic install CAS refused")
            self.breakpoints += (self.wrong_bp(request.breakpoint) if self.wrong_bp
                                 else request.breakpoint,)
            self.slots -= 1
            if self.fail_after_install:
                raise TimeoutError("install outcome uncertain")
        elif request.operation == "clear":
            current = [bp for bp in self.breakpoints if bp.id == model.BP_ID]
            if current != [request.breakpoint]:
                raise Refusal("simulated atomic clear CAS refused; foreign object preserved")
            self.breakpoints = tuple(bp for bp in self.breakpoints if bp.id != model.BP_ID)
            self.slots += 1
        if request.operation == self.remove_unrelated_on:
            # Deliberately broken adapter: must be detected, never reported safe.
            self.breakpoints = tuple(bp for bp in self.breakpoints if bp.id == model.BP_ID)
        start = self.clock.value
        self.clock.value += self.duration.get(request.operation, 0.01)
        ack = Ack(request.request_id, request.operation, request.owner, request.context,
                  request.clock_source, request.max_interval, start, self.clock.value, "confirmed")
        if self.bad_ack:
            ack = self.bad_ack(ack)
        if self.no_ack and request.operation == "install":
            return None
        return Receipt(ack, self.snapshot(), before if request.operation != "inspect"
                       and not self.omit_checked_before else None)


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "intent.json"
        self.identity = Identity("boot-unique-1", 0xFFFFF8016A000000,
                                 "simulated-debugger-session", "module-load-1")
        self.context = Context(self.identity, "simulated-stop-events", "stop-1", True, False,
                               "SIMULATED-engine", "a" * 64, "SIMULATED-kernel")
        self.time = FakeClock()
        self.transport = SimulatedTransport(self.context, self.time, self.path)
        self.evidence = SizeEvidence(True, 4, "SIMULATED-engine", "SIMULATED-kernel",
                                     "ARM64", "UNIT TEST ONLY, NO ENGINE OR HARDWARE PROOF", True,
                                     "a" * 64, "b" * 64, "SIMULATED:validator", "execute", "SIMULATED")
        self.pin = patch.object(model, "ACCEPTED_SIZE_EVIDENCE", (self.evidence,))
        self.pin.start()
        self.addCleanup(self.pin.stop)
        self.wrapper = self.make_wrapper()

    def make_wrapper(self, **kwargs):
        arguments = dict(store=FileStore(self.path), transport=self.transport,
                         clock=EpochClock(self.time.identity, self.time.now),
                         identity=self.identity, context=lambda: self.context,
                         evidence=self.evidence)
        arguments.update(kwargs)
        return BreakpointLifecycle(**arguments)

    def install(self):
        result = self.wrapper.install()
        self.assertEqual("INSTALLED", result.status, result)
        return self.transport.breakpoints[0]

    def state(self):
        return json.loads(self.path.read_text())["state"]

    def foreign(self):
        return Breakpoint(17, "hardware", "execute", 4,
                          self.identity.module_base + model.TIMEOUT_RVA, True, "FOREIGN",
                          1, 0xAA64, 0x14, 4, ".echo [FOREIGN]")

    def test_default_evidence_blocks_before_transport_or_intent(self):
        result = self.make_wrapper(evidence=SizeEvidence()).install()
        self.assertEqual("HOLD", result.status)
        self.assertIn("UNVERIFIED", result.reason)
        self.assertEqual([], self.transport.calls)
        self.assertFalse(self.path.exists())

    def test_arbitrary_verified_flags_are_not_reviewed_evidence(self):
        with patch.object(model, "ACCEPTED_SIZE_EVIDENCE", ()):
            self.assertEqual("HOLD", self.wrapper.install().status)
        self.assertEqual([], self.transport.calls)

    def test_reviewed_engine_evidence_canonical4_only_and_runtime_kernel_separate(self):
        evidence = model.load_reviewed_size_evidence()
        self.assertEqual(4, evidence.size)
        self.assertEqual("ENGINE_VALIDATED", evidence.validation_level)
        self.assertEqual("NOT_VALIDATED_LOCAL_DUMP", evidence.kernel_identity)
        context = replace(self.context, engine_identity=evidence.engine_identity,
                          engine_sha256=evidence.engine_sha256,
                          kernel_identity="separately-observed-runtime-kernel")
        with patch.object(model, "ACCEPTED_SIZE_EVIDENCE", (evidence,)):
            evidence.validate(context)
            with self.assertRaises(Refusal):
                replace(evidence, size=1).validate(context)
            with self.assertRaises(Refusal):
                evidence.validate(replace(context, engine_sha256="0" * 64))

    def test_reviewed_engine_evidence_tamper_refused(self):
        altered = Path(self.temp.name) / "altered-size-evidence.json"
        altered.write_text('{"canonical_size": 1}')
        with self.assertRaisesRegex(Refusal, "digest mismatch"):
            model.load_reviewed_size_evidence(altered)

    def test_install_and_clear_preserves_other_ids(self):
        other = replace(self.foreign(), id=3)
        self.transport.breakpoints = (other,)
        self.transport.slots = 1
        self.install()
        result = self.wrapper.cleanup()
        self.assertEqual("CLEARED", result.status, result)
        self.assertEqual((other,), self.transport.breakpoints)
        self.assertEqual("cleared", self.state())
        self.assertEqual(["inspect", "install", "inspect", "clear"], self.transport.calls)
        self.assertEqual("HOLD", self.wrapper.install().status)  # no rearm

    def test_id_collision_never_mutates(self):
        self.transport.breakpoints = (self.foreign(),)
        self.assertEqual("HOLD", self.wrapper.install().status)
        self.assertEqual(["inspect"], self.transport.calls)
        self.assertFalse(self.path.exists())

    def test_no_free_execution_slot_never_mutates(self):
        self.transport.slots = 0
        self.assertEqual("HOLD", self.wrapper.install().status)
        self.assertEqual(["inspect"], self.transport.calls)
        self.assertFalse(self.path.exists())

    def test_atomic_install_collision_after_inspection(self):
        def collide(request):
            if request.operation == "install":
                self.transport.breakpoints = (self.foreign(),)
        self.transport.hook = collide
        self.assertEqual("HOLD", self.wrapper.install().status)
        self.assertEqual("install_pending", self.state())
        self.assertEqual("FOREIGN", self.transport.breakpoints[0].owner)

    def test_uncertain_install_stays_pending_and_cleanup_can_clear(self):
        self.transport.fail_after_install = True
        result = self.wrapper.install()
        self.assertEqual("HOLD", result.status)
        self.assertEqual("install_pending", self.state())
        self.transport.fail_after_install = False
        self.assertEqual("CLEARED", self.make_wrapper().cleanup().status)
        self.assertEqual(1, self.transport.calls.count("install"))

    def test_missing_install_ack_stays_pending_and_cleanup_can_clear(self):
        self.transport.no_ack = True
        self.assertEqual("HOLD", self.wrapper.install().status)
        self.assertEqual("install_pending", self.state())
        self.assertEqual("CLEARED", self.wrapper.cleanup().status)

    def test_wrong_readback_type_size_access_processor_flags_refused(self):
        for changes in (dict(kind="software"), dict(size=1), dict(access="write"),
                        dict(engine_type=0), dict(processor_type=0x8664),
                        dict(flags=4), dict(data_access=2), dict(command_string="g"),
                        dict(flags=None), dict(one_shot=False), dict(address=123)):
            with self.subTest(changes=changes), tempfile.TemporaryDirectory() as directory:
                self.path = Path(directory) / "intent.json"
                self.transport = SimulatedTransport(self.context, self.time, self.path)
                self.transport.wrong_bp = lambda bp: replace(bp, **changes)
                wrapper = self.make_wrapper()
                self.assertEqual("HOLD", wrapper.install().status)
                self.assertEqual("install_pending", self.state())
                self.assertEqual("HOLD", wrapper.cleanup().status)
                self.assertNotIn("clear", self.transport.calls)

    def test_consumed_requires_exact_event_not_absence(self):
        bp = self.install()
        self.transport.breakpoints = ()
        self.assertEqual("HOLD", self.wrapper.cleanup().status)
        self.transport.consumed = (replace(bp, owner="FOREIGN"),)
        self.assertEqual("HOLD", self.wrapper.cleanup().status)
        self.transport.consumed = (bp,)
        self.assertEqual("CONSUMED", self.wrapper.cleanup().status)
        self.assertNotIn("clear", self.transport.calls)

    def test_foreign_id_after_install_never_cleared(self):
        self.install()
        self.transport.breakpoints = (self.foreign(),)
        self.assertEqual("HOLD", self.wrapper.cleanup().status)
        self.assertNotIn("clear", self.transport.calls)

    def test_atomic_replacement_during_clear_preserved(self):
        self.install()
        def replace_on_clear(request):
            if request.operation == "clear":
                self.transport.breakpoints = (self.foreign(),)
        self.transport.hook = replace_on_clear
        self.assertEqual("HOLD", self.wrapper.cleanup().status)
        self.assertEqual("FOREIGN", self.transport.breakpoints[0].owner)

    def test_adapter_removing_foreign_object_during_install_is_hold(self):
        self.transport.breakpoints = (replace(self.foreign(), id=3),)
        self.transport.slots = 1
        self.transport.remove_unrelated_on = "install"
        result = self.wrapper.install()
        self.assertEqual("HOLD", result.status)
        self.assertIn("unrelated breakpoint", result.reason)
        self.assertEqual("install_pending", self.state())

    def test_adapter_clearing_owned_and_foreign_objects_is_hold(self):
        self.transport.breakpoints = (replace(self.foreign(), id=3),)
        self.transport.slots = 1
        self.install()
        self.transport.remove_unrelated_on = "clear"
        result = self.wrapper.cleanup()
        self.assertEqual("HOLD", result.status)
        self.assertIn("unrelated breakpoint", result.reason)
        self.assertEqual("installed", self.state())

    def test_wrong_boot_session_or_module_incarnation_refuses_cleanup(self):
        self.install()
        for changes in (dict(boot_id="another-boot"), dict(debugger_session="another-session"),
                        dict(module_incarnation="module-reloaded")):
            with self.subTest(changes=changes):
                self.context = replace(self.context, identity=replace(self.identity, **changes))
                self.assertEqual("HOLD", self.wrapper.cleanup().status)
        self.assertEqual(["inspect", "install"], self.transport.calls)

    def test_no_pending_confirmation_required(self):
        self.install()
        self.context = replace(self.context, pending=True)
        self.assertEqual("HOLD", self.wrapper.cleanup().status)
        self.assertNotIn("clear", self.transport.calls)

    def test_wrong_ack_or_interval_is_hold(self):
        for change in (dict(owner="wrong"), dict(disposition="pending"), dict(max_interval=999),
                       dict(started=-1), dict(clock_source="wrong")):
            with self.subTest(change=change):
                self.transport.bad_ack = lambda ack: replace(ack, **change)
                self.assertEqual("HOLD", self.wrapper.install().status)
                self.assertFalse(self.path.exists())

    def test_expired_cleanup_still_clears_but_reports_hold(self):
        self.install()
        self.time.value = 191.0
        result = self.wrapper.cleanup()
        self.assertEqual("HOLD", result.status)
        self.assertEqual("cleared", result.state)
        self.assertIn("deadline exceeded", result.reason)
        self.assertFalse(json.loads(self.path.read_text())["deadline_met"])
        self.assertEqual((), self.transport.breakpoints)

    def test_preinstall_inspection_counts_toward_deadline(self):
        self.transport.duration["inspect"] = 90
        self.assertEqual("HOLD", self.wrapper.install().status)
        self.assertEqual(["inspect"], self.transport.calls)
        self.assertFalse(self.path.exists())

    def test_slow_durable_intent_cannot_dispatch_install_after_deadline(self):
        original_create = self.wrapper.store.create
        def slow_create(record):
            original_create(record)
            self.time.value += 91
        self.wrapper.store.create = slow_create
        result = self.wrapper.install()
        self.assertEqual("HOLD", result.status)
        self.assertIn("before mutation dispatch", result.reason)
        self.assertEqual("install_pending", self.state())
        self.assertEqual(["inspect"], self.transport.calls)
        self.assertEqual((), self.transport.breakpoints)

    def test_late_install_remains_pending_can_be_safely_cleaned(self):
        self.transport.duration["install"] = 91
        self.assertEqual("HOLD", self.wrapper.install().status)
        self.assertEqual("install_pending", self.state())
        result = self.wrapper.cleanup()
        self.assertEqual(("HOLD", "cleared"), (result.status, result.state))

    def test_clock_source_change_and_callback_failure_refuse_cleanup(self):
        self.install()
        self.time.source = "different-process-clock"
        self.assertEqual("HOLD", self.make_wrapper().cleanup().status)
        self.time.source = "test-process-monotonic-1"
        def fail():
            raise RuntimeError("source unavailable")
        result = self.make_wrapper(context=fail).cleanup()
        self.assertEqual("HOLD", result.status)
        self.assertNotIn("clear", self.transport.calls)

    def test_epoch_change_within_operation_is_hold(self):
        def change_epoch(request):
            self.context = replace(self.context, epoch="intervening-resume")
        self.transport.hook = change_epoch
        self.assertEqual("HOLD", self.wrapper.install().status)
        self.assertFalse(self.path.exists())

    def test_existing_exclusive_lock_refuses(self):
        self.path.with_name(self.path.name + ".lock").write_text("another operation")
        self.assertEqual("HOLD", self.wrapper.install().status)
        self.assertEqual([], self.transport.calls)

    def test_contradictory_free_slots_refused(self):
        self.transport.breakpoints = (replace(self.foreign(), id=1), replace(self.foreign(), id=2))
        self.transport.slots = 1
        result = self.wrapper.install()
        self.assertEqual("HOLD", result.status)
        self.assertIn("contradictory", result.reason)
        self.assertNotIn("install", self.transport.calls)

    def test_atomic_checked_before_missing_stays_pending(self):
        self.transport.omit_checked_before = True
        result = self.wrapper.install()
        self.assertEqual("HOLD", result.status)
        self.assertEqual("install_pending", self.state())
        self.transport.omit_checked_before = False
        self.assertEqual("CLEARED", self.wrapper.cleanup().status)

    def test_inert_blueprint_has_stop_only_owner_marker(self):
        blueprint = self.wrapper.installation_blueprint("1" * 32)
        self.assertEqual("INERT_PROPOSAL_ONLY", blueprint["execution"])
        self.assertIn("ba17 e 4 /1", blueprint["proposed_command"])
        self.assertEqual("UNCONFIRMED", blueprint["text_parser"])
        self.assertNotIn("; g", blueprint["proposed_command"])
        self.assertNotIn(".else", blueprint["proposed_command"])

    def test_noninjected_adapter_refused(self):
        self.transport.mode = "LIVE"
        self.assertEqual("HOLD", self.wrapper.install().status)
        self.assertEqual([], self.transport.calls)


if __name__ == "__main__":
    unittest.main()
