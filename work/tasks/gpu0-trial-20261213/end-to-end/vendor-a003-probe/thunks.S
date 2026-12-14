.text
.p2align 2
start_gate:
 cbnz w8, old_path
 ldr w9,[x20,#0x1198]
 cmp w9,#0x71
 b.ne not_ready
 ldr w9,[x20,#0x1130]
 movz w10,#0xa001
 movk w10,#0x65,lsl #16
 cmp w9,w10
 b.ne not_ready
 ldr w9,[x20,#0x15d8]
 cbnz w9,not_ready
 ldr x9,[x20,#0x1868]
 cbnz x9,not_ready
 adr x9,packet
 add x2,x20,#1,lsl #12
 add x2,x2,#0x5e0
 mov x10,x2
 mov w11,#40
copy_packet:
 ldp x12,x13,[x9],#16
 stp x12,x13,[x10],#16
 subs w11,w11,#1
 b.ne copy_packet
 brk #1
old_path:
 brk #2
not_ready:
 brk #3
exit_gate:
 cbz w19,old_failure
 ldr w8,[x20,#0x15dc]
 cbnz w8,old_success
 movz w19,#0x0100
 movk w19,#0xe1a1,lsl #16
 brk #4
old_failure:
 brk #5
old_success:
 brk #6
.p2align 2
packet:
.incbin "expected-archive.bin"
