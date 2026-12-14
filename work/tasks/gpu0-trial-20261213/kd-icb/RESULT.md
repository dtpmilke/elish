# EL: live ICB capture, 13 December 2026

Authorized one-shot debug boot. Ordinary default and display order were preserved and BCD export verified before setting the sequence. Temporary E190… UEFI sent by Fastboot to verified elish hardware after the restart reached Android. No partitions or drivers flashed, no GPU binding changes, no large dump.

USB EEM KD reached Windows ARM64 build 26100 at 00:51:26 +04. At the pinned qcpep ICB initialization return (RVA 0x132904): W0 = 0 (failure), initialization state = 1, secondary state = 0, ICB arbiter handle = null. A single page of the live command database was read through the PEP pointer. Header v1, magic 0x0C0330DB. Every one of the 37 live BCM names and addresses matched the independently pinned AOP array. The live list lacks SN14 and SN15; SN11=0x500A4 and SN12=0x50088. Page SHA256 e3ae3438165c528ea2b0e68b54af73feeeaad5884e1a0171d5f74975cba4daef. Reproducible via verify-live.py.

The resource mismatch is a proven hard prerequisite failure for the installed PEP's expected list, and explains why it cannot register the ICB arbiter even if all earlier dependencies pass. The capture did not record the exact first failing lookup or rule out additional initialization faults. Replacing only the two names creates a duplicate SN11; old nine-name patched build is not a safe fix. No GPU acceleration was demonstrated.

Windows continued beyond the initial debugger break. USB EEM resolved EL, but ordinary SSH timed out and USB SSH rejected the key; no identity or access settings modified. The original loader remains default, but deletion of the temporary BCD entry remains pending until normal connectivity returns. No second restart issued.

Cleanup: connected to the same pinned SSH host on its new Wi-Fi DHCP lease. BasicDisplay confirmed. Removed the temporary loader and verified original default, original display order and no pending boot sequence. No additional reboot; current Windows process remains the diagnostic boot until normal restart.
