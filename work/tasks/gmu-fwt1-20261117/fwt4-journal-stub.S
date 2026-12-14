.syntax unified
.thumb
.arch armv7-m
.section .text,"ax",%progbits
.global _start
.thumb_func
_start:
    push.w {r0-r5, r12, lr}
    mrs r4, apsr
    mrs r5, basepri
    ldr r0, info_address
    ldr r2, [r0]
    str r2, [sp, #0]
    movs r0, #0x21
    ldr r1, irq_marker
    bl journal
    msr basepri, r5
    msr apsr_nzcvq, r4
    pop.w {r0-r5, r12, lr}
    b.w resume
.balign 4
info_address: .word 0x1807e66c
irq_marker: .word 0x48464934
.extern journal
.extern resume
