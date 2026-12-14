Goal: restore a verified control channel before further GPU/sleep experiments.
Owner: COORDINATOR ONLY. Never assign this task to an autonomous device worker.
Prerequisites: BCD correction and independent validation accepted, current tablet state checked, RUNBOOK read, explicit user permission for deployment/boot.
Scope: one agreed change and one boot; fastboot boot only, no flashing. Establish debugger connection and stopped/running state from fresh evidence. A reboot is not a clean shutdown; no automatic .reboot, Power reset, or KD termination merely due to timeout.
Deliverables: exact image/BCD hashes, fresh host/device timestamps, evidence of KD/USB/SSH connectivity, Wi-Fi and touch check, rollback and NEXT.md.
Acceptance: command channel verified, not merely PnP status or stale log. If transport fails, preserve evidence and stop; no blind reboot loops.
Budget: user-controlled device procedure, no worker hard timeout. Card stays blocked until user gate.
