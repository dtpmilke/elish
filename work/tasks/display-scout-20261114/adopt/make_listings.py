import sys,io; sys.path.insert(0,'.')
from pex import *
out=io.StringIO()
def sec(t,lo,hi):
    out.write('\n### %s  [%x..%x] (%s)\n'%(t,lo,hi,sec_of(lo)))
    a=lo
    while a<hi:
        if a in INS:
            m,o,w=INS[a]; out.write('%x: %08x  %s %s\n'%(a,w,m,o))
        a+=4
out.write('p1k sha1 4db6951ec76dd68dc6ce4afb0a3eaccdd49f8c76; image base 0x140000000; адреса = RVA\n')
sec('128bf8: HAL-select по DSI_HW_VERSION (global [0x1c6fb0]+0x94000)',0x128bf8,0x128c24)
sec('101b00 open: HAL-select + skip-бит (101c28/101c38) + HW-часть',0x101c08,0x101cac)
sec('101b00 open: PHY-enable через HAL+0x20 и 0x1f1',0x101d04,0x101d94)
sec('101f28 close: skip-бит 101f98',0x101f88,0x101fb8)
sec('102410 release: refcount + MMIO',0x102484,0x102580)
sec('100790 dispatcher: вход/таблица',0x100830,0x100858)
sec('100790 cmd4 (PHY/PLL): 100990..100b44',0x100990,0x100b30)
sec('f5100: сборка флагов open',0x1523c if False else 0xf523c,0xf5270)
sec('f5288 -> [out+0x1a0]=w4',0xf5780,0xf579c)
sec('f7fb0 adopt: флаг [ctx+0xe08] и стартовый цикл',0xf7fd4,0xf8034)
sec('f7fb0: inline release (MMIO) f80b8..f8170',0xf80b8,0xf8174)
sec('f7fb0: путь adopt f81a0..f8290',0xf81a0,0xf8290)
sec('f3668: вызов f5288 (w4) и 1019d8/1020e0/102c10',0xf3814,0xf38e8)
sec('f3668: f3a80 skip-бит [params+0x278]',0xf3a78,0xf3a88)
sec('f5078: DCS-sequence sender целиком',0xf5078,0xf5100)
sec('ae4c0: установка adopt-флага 0x220ED8',0xae640,0xae700)
sec('f2e08: power-on цикл (teardown + f5100 + open)',0xf2e8c,0xf2f3c)
sec('99d38: SetPower-обёртка',0x99d54,0x99e18)
sec('e2490: SetPower op (w1==1 -> f2e08, иначе f3188)',0xe24e4,0xe2530)
open('listings.txt','w',encoding='utf-8').write(out.getvalue())
print(len(out.getvalue()))
