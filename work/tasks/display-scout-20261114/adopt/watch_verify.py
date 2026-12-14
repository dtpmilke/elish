import sys; sys.path.insert(0,'.')
from pex import *
# 10 неостанавливающих точек (все в .text). Команда: bp qcdxkm8250+0x<RVA> "r <regs>; gc". Показывать только РЕГИСТРЫ (не dd по MMIO: чтение MMIO под kd давало SEA/зависание).
W=[(0x128c0c,'вход выбора HAL: cmp w8,w10,lsr#28','r x10  (w10 = DSI_HW_VERSION; 0x20040000 => набор v2.4)'),
 (0x101c38,'open: проверка skip-бита (tbnz w8,#0)','r x8 x19 x22  (w8 = params[+0x40]; bit0=1 => HW-skip)'),
 (0x101d8c,'open: включение ctrl, str 0x1f1 -> [x10+4]','r x10 x11  (x10 = база DSI ctrl: +0x2000 для ctrl1; w11 = 0x1f1)'),
 (0x12c5b0,'запись GLBL_CTRL (PHY+0x18=0x10), str w10,[x9,#0x418]','r x9 x10  (адрес регистра = x9+0x418)'),
 (0x12d0b0,'вход HAL+0x28 (PLL/CMN конфиг)','r x0 x1 x30  ([x0] = idx ctrl; блок параметров PLL)'),
 (0x100990,'cmd4 в 100790 (PHY enable + PLL + HAL+0x30)','r x20 x21 x25  (w20 = idx ctrl, x21 = параметры)'),
 (0xf5078,'вход отправки DCS-последовательности (Init/Term/пред-seq)','r x0 x2 x3 x30  (x2 = указатель, [x2] = длина пакета)'),
 (0x9fb98,'вход панельного callback (reset/power/notify)','r x0 x1 x30  (w1 = id события: 0x10 / 0x20 / ...)'),
 (0xf7fec,'f7fb0: cmp w27,#0 (adopt-флаг [ctx+0xe08])','r x27 x0  (w27 = флаг; !=0 => adopt-ветка)'),
 (0xf3888,'f3668: tbnz w8,#0 (skip 1019d8/104298)','r x8  (w8 = [sp+0x280] = w4 f5288)'),
]
for a,t,r in W:
    assert a in INS and sec_of(a)=='.text', hex(a)
    print('%-7x %-54s %s'%(a,t,r))
print()
print('# Дополнительно (не входят в 10):')
EX=[(0xae660,'adopt-флаг 0x220ED8 (ветка bit16), str w26,[x20,x8]','r x20 x8 (адрес записи = x8+x20)'),
    (0xae6fc,'adopt-флаг (ветка bit17)','r x20 x8'),
    (0xf8030,'f7fb0: cbz x9 (прежний handle => teardown)','r x9'),
    (0x127c20,'вход ctrl soft reset','r x0 x30'),
    (0xf702c,'f6fa8: успех опроса статуса','(если не доходит - опрос уходит в таймаут 150x20 мс)'),
    (0xf3d30,'вход DCS-транзакции (DMA) вне f5078','r x0 x30')]
for a,t,r in EX:
    assert a in INS and sec_of(a)=='.text', hex(a)
    print('%-7x %-54s %s'%(a,t,r))
