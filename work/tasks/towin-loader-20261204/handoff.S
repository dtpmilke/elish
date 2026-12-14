    .text
    .p2align 2
    .global elish_tail_enter_bdfsid
    .type elish_tail_enter_bdfsid, %function

/*
 * Last jump only, equivalent to the end of the pinned bdfsid BootShim.
 * Call from EL1/EL2 after ExitBootServices (when applicable) and platform
 * quiesce, with identity-addressed code and the verified FD at 0x9fc00000.
 * The caller is responsible for cache maintenance and avoiding the FD and SEC
 * stack ranges. x0 may carry the input FDT, which this bdfsid SEC ignores.
 * Returns 1 for an incompatible CPU state. A successful jump does not return.
 */
elish_tail_enter_bdfsid:
    mrs x9, CurrentEL
    cmp x9, #8
    b.eq .Lel2
    cmp x9, #4
    b.ne .Lbad_state
    mrs x9, SCTLR_EL1
    b .Lcheck_state
.Lel2:
    mrs x9, SCTLR_EL2
.Lcheck_state:
    mov x10, #0x1005         // SCTLR.I | SCTLR.C | SCTLR.M
    tst x9, x10
    b.ne .Lbad_state
    mrs x9, DAIF
    and x9, x9, #0x1c0      // A | I | F
    cmp x9, #0x1c0
    b.ne .Lbad_state
    msr daifset, #8          // Mask debug exceptions before committing.
    dsb sy
    isb
    movz x8, #0x9fc0, lsl #16
    mov x1, xzr
    mov x2, xzr
    mov x3, xzr
    br  x8
.Lbad_state:
    mov w0, #1
    ret
    .size elish_tail_enter_bdfsid, .-elish_tail_enter_bdfsid
