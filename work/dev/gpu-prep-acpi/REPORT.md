# GPU Bringup Preparation Report (Team G5)

## Summary
Completed preparatory tasks for GPU bringup on Xiaomi Pad 5 Pro (elish, SM8250 / Adreno 650).
- **ACPI:** Fixed B9 (MMU1 `_HRV` conflict) and B11 (HFI IRQ).
- **KD:** Developed 5 safety-compliant inspection scripts.
- **Deployment:** Established a robust "One Edit = One Boot" protocol with validated hash verification.

## Work Performed

### 1. ACPI Fixes (Task-1)
- **Problem:** `MMU1` _HRV conflict (B9) and missing HFI IRQs in GPU0 (B11).
- **Solution:** 
  - DSDT patch to remove `Alias (\_SB.SVMJ, _HRV)` in `MMU1`.
  - SSDT override (`SSDT_ELSHGPU.b9b11.asl`) to define `Method (_CRS)` and `Method (RESI)` for `GPU0` including interrupts `0x150`, `0x151`.
- **Proof:** `diff-dsdt.patch` and `diff-ssdt.patch` in workspace.

### 2. KD Scripts (Task-2)
- **Goal:** Observe GMU/ZAP/HFI/CP phases.
- **Safety:** No MMIO accesses, RAM-only, $\le 2$ hardware breakpoints, $$>< syntax used.
- **Scripts:** `gpu-kd-setup.txt`, `gpu-kd-pep-check.txt`, `gpu-kd-gmu-zap.txt`, `gpu-kd-hfi-bw.txt`, `gpu-kd-cp-ring.txt`.

### 3. Deploy Manifest (Task-3)
- **Protocol:** "One Edit = One Boot" approach.
- **Verification:** All component SHA1/SHA256 hashes validated (including correction of `qcdxkmsuc8280.mbn`).

### 4. Verification (Task-4)
- **ACPI:** SSDT compiles cleanly (0 errors), patched DSDT maintains baseline error count.
- **KD Scripts:** Safety confirmed (0 MMIO, 0 hardware breakpoints in use).
- **Manifest:** Sequence and rollback commands verified.

## Conclusion
All objectives are achieved and the system is ready for the GPU bringup session.

---
*Signed, Lead Team G5*
