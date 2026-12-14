.text
stp x29, x30, [sp, #-0x20]!
mov x29, sp
stp x19, x20, [sp, #0x10]
mov x19, x0
bl #-3376768
cbz w0, #112
ldr x8, [x19, #0x1080]
tbz w8, #13, #104
tbz w8, #14, #100
mov x0, x19
mov w1, #2
bl #-3376036
add w20, w0, #2
mov x0, x19
mov w1, w20
bl #-3386612
cbz x0, #80
movz w8, #0x0001
movk w8, #0x70e6, lsl #16
stp w8, wzr, [x0]
str wzr, [x19, #0x1180]
add x1, x0, #8
add x4, x0, w20, uxtw #2
mov w3, w20
mov w2, #2
mov w5, #0
mov x0, x19
bl #-3376044
mov x0, x19
bl #-3387012
cbz w0, #24
mov x0, x19
bl #-3376880
ldp x19, x20, [sp, #0x10]
ldp x29, x30, [sp], #0x20
ret
mov w0, #0
b #-16
