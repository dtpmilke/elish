import sys,io,struct
sys.dont_write_bytecode=True
sys.path.insert(0,'C:/elish-pc/work/tasks/display-scout-20261114/mdp')
from pex import *
out=io.StringIO()
W=out.write
W('# flip-scout listings. p1k unsigned sha1 4db6951ec76dd68dc6ce4afb0a3eaccdd49f8c76; адреса = RVA (image base 0x140000000); capstone по байтам p1k\n')
W('# Все функции ниже лежат в .text (kd-точки допустимы), кроме указанных PAGE.\n')
def sec(title,lo,hi):
    W('\n### %s  [%x..%x] (%s)\n'%(title,lo,hi,sec_of(lo)))
    a=lo
    while a<hi:
        if a in INS:
            m,o,w=INS[a]; W('%x: %08x  %s %s\n'%(a,w,m,o))
        a+=4
W('\n## 0. DDI-таблица DriverEntry 0x132e8 (стек sp+0x50 = DRIVER_INITIALIZATION_DATA, Version=0xf003): скрипт ddi_tab3.py, вывод ddi_tab_out.txt\n')
W('   tab+0x140 SVA=0xa1c0; tab+0x288=0xa590 (MPO1); tab+0x310=0xabe0 (MPO2); tab+0x348=0xb2e0 (MPO3, см. ниже); 0x276840 (tab+0x2c8) = DxgkDdiRenderGdi-подобный разбор записей типов 1..7, НЕ флип\n')
W('   [факт] смещения DXGADAPTER-DDI не линейны относительно tab (+0x140 верно только в начале), поэтому MPO3 опознан по полям DXGKARG, а не по смещению.\n')
sec('b2e0 = DDI SetVidPnSourceAddressWithMultiPlaneOverlay3: x0=ctx, x1=DXGKARG (+0 SourceId, +8?, +0xc PlaneCount<=10, +0x10 ppPlanes) - чтение полей',0xb2e0,0xb340)
sec('b2e0: вызов 243f8(ctx+0x3ba0,&req,extra) и пост-обработка',0xbc60,0xbca0)
sec('243f8: объект источника [[ctx_disp+0xf50]+SourceId*8]; ==0 -> return 0 (молча); [src+0x1290]>=2 -> ошибка',0x24420,0x24450)
sec('243f8: вызов 240a8(disp,src,extra,flags) после копирования плоскостей в слои src+LayerIndex*0x1d8',0x24930,0x24950)
sec('240a8: sink = [[disp+0xf10] + target*0x318 + 0x300]; blr [vtbl+0x80] (=26c80 SetLayers) (guard-check 0x14a590)',0x24190,0x241f0)
sec('26c80: apply: 36f80([sink+0x538], w1, 1)',0x27590,0x275b0)
sec('36f80: тип из x1: 0x1000000 -> req-дисплей, 0x2000000, 0x4000000 -> слой; затем b21d8',0x36f80,0x36ffc)
sec('b21d8: вызовы 98608 (дисплей-req), c1650 (слой), a6d10 (flush) ',0xb2400,0xb2440)
sec('b21d8: b2478/b250c = 98608; b2560/b2590 = a6d10 (CTL_FLUSH); условие (param_3&1)',0xb2550,0xb25a0)
sec('98608: вызовы a08c0@990a4, a1068@991f0, c6c58@99290 (очистка), c1650-цикл @99874/998d4 (активные слои [req+0x30])',0x99860,0x998e0)
sec('c1650: слой: [layer+0x40]==0 -> 2; [layer+0x20] bit16 -> пропуск; [layer+0x28]==0 -> c1700, иначе c41d8+c2040 (пара)',0xc1650,0xc1700)
sec('c42e0: два c6c58 подряд: rect1 (pipe+10, cfg #1) затем rect0 (pipe); для 0xd -> 0x17 затем 0xd',0xc4490,0xc44e0)
sec('c2040: цикл по 2 слоям пары -> c6c58 (c26f4), затем сбор flush-маски через b0c20 (c28c8)',0xc26d0,0xc2700)
sec('c2040: накопление маски: [layer+(9+i)*8]!=0 и [ctx+0x1060]!=0 (иначе маска не пополняется)',0xc28a0,0xc2910)
sec('c1700: c42e0@c1dec (только при ctx+0xf00 bit14 и layer[0x20] bit18), затем c6c58@c1da0',0xc1d60,0xc1e30)
sec('c6c58: c6108 при cfg[0]!=0 @c6dbc, c67d8 при cfg[1]!=0 @c6dd0',0xc6da0,0xc6de0)
sec('c6108 (SSPP SRC: +0x5014 SRC0_ADDR, +0x5018.. , +0x5024 YSTRIDE0, +0x5030 SRC_FORMAT, +0x5034 UNPACK, +0x5038 OP_MODE; rect1: +0x5174/5178/517c)',0xc6108,0xc6170)
sec('c67d8: SRC_XY +0x5008, SRC_SIZE +0x5000, OUT_XY +0x5010, OUT_SIZE +0x500c (rect1: +0x5168/516c/5164/5160)',0xc67d8,0xc68b8)
sec('c78e8(w0=CTL, x1->{[0]=layers->c7220,[1]=ctl->c74a8/c75c0/c76e0,[2]=LM->ca6b0})',0xc78e8,0xc7908)
sec('c7220: LM из [x1], stage-список из [x1+0x10]; case 0xd -> CTL_LAYER_EXT2[3:0], 0x17 -> EXT2[19:16] (см. decompile)',0xc7220,0xc7260)
sec('c79f0 CTL_FLUSH: str mask -> [CTL+0x2018] @c7ab4; CTL_START [CTL+0x201c] только при w2==2 или w3&1 @c7ac8',0xc7aa0,0xc7ad0)
sec('a6d10: flush выполняется, только если accum[(path0.slot+3)]!=0; c79f0 @a6ee4/@a70dc',0xa6d10,0xa6d70)
sec('a7bc0: заполнение path[i] (ctx+0x1068+i*0x1a0: +0 CTL, +4 slot, +8 LM, +0xc, +0x10 INTF, +0x14 PP); перед этим a8070() задаёт [ctx+0x1060] (число путей)',0xa7c30,0xa7c90)
sec('b0c20: mask=0 если path[+4]==0; таблица бит CTL_FLUSH по слоту (DMA2 = 0x1000000 для слотов 14 и 18)',0xb0c20,0xb0c78)
sec('cef10 (MDSS major 6): таблица смещений SSPP 0x21f4c0[pipe_id]: DMA0..2 0x20000/0x22000/0x24000 + rect1 0x15..0x17',0xcefe0,0xcf040)

sec('SEAM: ForceSeamlessBootTransition (реестр=1) -> cbnz w8 пропускает 36560 (@29c020, слово 35000328) и 366f0 (@29c114, слово 35000308) [PAGE]',0x29c018,0x29c030)
sec('SEAM: 366f0 gate @29c114 (PAGE)',0x29c10c,0x29c120)
sec('36560 (SEAM-SAVE-RESET): [ctx+0x3c]==1 && [ctx+0xe08]==1 -> a02b0(idx, buf) @36694, delay 18 ms',0x36660,0x366a0)
sec('366f0 (SEAM-RESTORE): те же условия -> a21d0(idx, buf) @367a4',0x36780,0x367b0)
sec('a02b0: c7b40(HW stage read-back) @a03ac, c78e8 @a043c (cfg[0]!=0, список стадий ПУСТОЙ = сброс CTL_LAYER), b0c20(0x110) и c79f0 @a050c',0xa0390,0xa0450)
sec('a02b0: flush сброса c79f0 @a050c',0xa04f0,0xa0518)
sec('a21d0: re-stage СОХРАНЁННЫХ слотов (slot->pipe через 0x191d78): c78e8 @a2320, c79f0 @a23e4',0xa2300,0xa2330)
sec('a8380 init-топология: c78e8 @a8450 (cfg[0]=NULL -> c7220 не вызывается)',0xa8440,0xa8460)
open('C:/elish-pc/work/tasks/display-scout-20261114/flip/listings-flip.txt','w',encoding='utf-8').write(out.getvalue())
print(len(out.getvalue()))
