import sys,io
sys.path.insert(0,'C:/elish-pc/work/tasks/display-scout-20261114/mdp')
from pex import *
out=io.StringIO()
out.write('p1k unsigned sha1 4db6951ec76dd68dc6ce4afb0a3eaccdd49f8c76; адреса = RVA (image base 0x140000000); дизасм capstone по байтам p1k\n')
def sec(t,lo,hi):
    out.write('\n### %s  [%x..%x] (%s)\n'%(t,lo,hi,sec_of(lo)))
    a=lo
    while a<hi:
        if a in INS:
            m,o,w=INS[a]; out.write('%x: %08x  %s %s\n'%(a,w,m,o))
        a+=4
sec('99ea0: сравнение текущего ([0x220ed8+idx*0x1b18]) и запрошенного состояния; равны -> return 0',0x99f28,0x99f4c)
sec('98608: запрос w2=[req+0x2a4], текущее w3=[ctx+0xe08]; PRE-уведомление 0x40000 (lr 986EC); 99ea0; POST 0x20000 (lr 98778)',0x98690,0x986f4)
sec('98608: вызов 99ea0(idx,state) и POST-уведомление',0x98724,0x98780)
sec('9fb98: диспетчер клиента [0x21f5a0+0x350a8+idx*0x58] (cbz -> ret 3)',0x9fbc8,0x9fc2c)
sec('ac9c0: уведомление 0x80000 по дисплеям (lr AD444); bit17 [0x220fd0+idx*0x1b18] -> b1c98',0xad424,0xad448)
sec('2c5028 (CommitVidPn-цепочка): vtbl+0xa8(obj,1,..) = SetPower(ON) если [obj+0x26c]==0',0x2c58c8,0x2c5920)
sec('2c4a80: vtbl+0xa8(obj,0,w22) = SetPower(OFF) при снятии источника (2c64b8 -> 2c4d48 -> 2c4a80)',0x2c4b90,0x2c4bd8)
sec('2c4e58 (вызывается из DDI QueryInterface 6fc0 @7654 = crashdump-интерфейс): vtbl+0xa8(obj,1,0)',0x2c4ec0,0x2c4ef4)
sec('2ced20: SetPower-метод (vtbl 0x14c6a0+0xa8): b2fa8(kind=1,{state}) через 37310',0x2ced20,0x2ced24)
sec('981e8: запись INTF+0x0 (TIMING_ENGINE_EN) = 0 @9831c',0x982ec,0x98334)
sec('98408: запись INTF+0x0 = 1 @9852c (video) / = 0 @98570 (не video)',0x98500,0x98588)
sec('29ba78..: ActivatePageTable x3, ForceSeamlessBootTransition (строка 0x343128) -> 36560 (сохранить слои и CTL reset) ',0x29bf2c,0x29bf3c)
sec('29ba78..: чтение реестра и 36560',0x29bffc,0x29c030)
sec('29ba78..: ActivatePageTableDisplay(+0x4160/+0x4170, w1=0x80000006) и 366f0',0x29c084,0x29c0a0)
sec('29ba78..: ветка 366f0',0x29c0d8,0x29c120)
sec('174f0 ActivatePageTable(entry,mode): vtbl+0x50',0x174f0,0x17540)
sec('ca098: сборка cfg для C8570 (cfg+0x60/+0x68/+0x58/+0x50/+0x48 = tear-check; cfg+0/+8/+0x20/+0x28 = 0 => без INTF_MUX/тайминга)',0xca0e8,0xca16c)
sec('f5078: список пакетов [u32 len][u8 dtype][payload len-1]; 0 = конец',0xf5078,0xf5100)
sec('b2fa8 kind1: [obj+0x2a4]=(v==1); [obj+0x120c]|=0x20000',0xb3040,0xb3070)
sec('e2490: SetPower op: w1==1 -> f2e08, иначе f3188',0xe24a8,0xe24ec)
sec('2c6198 (SVIS-обработчик, вызыватели 28d8b0 и 27e1d0): всегда 240a8(ctx,src,0,0) -> vtbl+0x80 (26c80)',0x2c6374,0x2c638c)
sec('c8570: тест cfg[0] (x2=[x19]) перед INTF_MUX/c8150; cfg[+0x40]=w13 (E1cj: 0)',0xc8594,0xc85c0)
sec('ac9c0: a02b0(idx,0) только при bit0 [0x2204c0+idx*0x1b18] (x8=x20+0xf20, x20=0x21f5a0)',0xacd9c,0xacdb4)
sec('f6100 kind=1 (f6168..f6198: f7048 -> and 0xffffffbf -> f5078([ctx+0x358]); 9fb98(0x20))',0xf6160,0xf61a0)
sec('f3188: вызов f6100(idx,1) @f32e4/f32ec',0xf32e0,0xf32f0)
open('C:/elish-pc/work/tasks/display-scout-20261114/mdp/listings-mdp.txt','w',encoding='utf-8').write(out.getvalue())
print(len(out.getvalue()))
