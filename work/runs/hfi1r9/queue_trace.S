/* Fixed trace points for the stock A650 HFI queue reader. */
.syntax unified
.thumb
.arch armv7-m
.text
.macro site name
    .global \name
    .thumb_func
\name:
.endm
.macro save
    push.w {r0-r5,r12,lr}
    mrs r4, apsr
    mrs r5, basepri
.endm
.macro restore
    msr basepri, r5
    msr apsr_nzcvq, r4
    pop.w {r0-r5,r12,lr}
.endm
.macro emit tag
    movs r0, #0x21
    movw r1, #\tag
    movt r1, #0x5239
    bl journal
.endm
/* r6 is the selected queue; the saved LR identifies the two drain calls.
 * New frame 32 + local area 72 + saved LR offset 28 = 132. */
.macro filter skip
    ldr r0, =0x10005e48
    cmp r6, r0
    bne \skip
    ldr r0, [sp,#132]
    movw r1, #0x610b
    cmp r0, r1
    beq 9f
    movw r1, #0x619f
    cmp r0, r1
    bne \skip
9:
.endm
site irq
    save
    ldr r2, =0x1807e220
    ldr r2, [r2]
    ldr r0, =0x1807e66c
    ldr r0, [r0]
    str r0, [sp]
    emit 10
    ldr r2, [sp]
    emit 1
    restore
    b.w irq_next
site indices
    save
    filter 1f
    /* Emit the full register values, including unexpected high bits. */
    movw r1, #0x610b
    cmp r0, r1
    bne 2f
    emit 7
    b 3f
2:  emit 8
3:  ldr r2, [sp,#12]
    emit 9
    ldrd r2, r3, [sp,#8]
    uxth r2, r2
    orr.w r2, r2, r3, lsl #16
    emit 2
1:  restore
    mov.w r8, #0x1f4
    b.w indices_next
site length
    ldrh r0, [r1]
    ubfx r0, r0, #8, #8
    save
    filter 1f
    ldr r2, [sp]
    emit 3
1:  restore
    b.w length_next
site discard
    str r3, [r7,#0x28]
    save
    filter 1f
    mov r2, r3
    emit 6
1:  restore
    movs r4, #3
    b.w discard_next
site copied
    save
    filter 1f
    ldr r2, [r9]
    emit 5
1:  restore
    movs r1, #0
    mov r0, r5
    b.w copied_next
site result
    /* All exits converge here. Only success (r4=0) falls through from 6674. */
    cbnz r4, 2f
    save
    filter 1f
    ldr r2, [sp]
    emit 4
1:  restore
    b.w result_success
2:  cmp r4, r8
    b.w result_error
    .ltorg
