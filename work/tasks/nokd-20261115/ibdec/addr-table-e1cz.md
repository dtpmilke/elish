# e1cz: полная таблица адресов (сгенерировано ibdec.py)

| адрес | зона | регистр/пакет (кол-во) | R/W | блок GPU [г] | размер B | addr & 0xFFFF | addr & ~0xFFFF | флаги проверки | где (IB-тег+смещение байт) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0x24_0048c000 | Z24(поверхности) | RB_2D_DST x1; RB_MRT[0].BASE x2; RB_BLIT_DST x2 | W | RB/CCU | - | 0xc000 | 0x24_00480000 | FLOOR64K_IN_FREED,WIN64K_OVERLAPS_FREED,FLOOR64K==FAR | ASYN+0x134, 0062e010+0x10, LOAD+0xd8, 0062e010+0x10 (+1) |
| 0x27_00000000 | Z27(индексы?) | DRAW_INDX_OFFSET INDX_BASE (SRC=DMA) x11 | R | PC/VFD(index fetch) | 0xc | 0x0000 | 0x27_00000000 | - | VBIN+0x8c, VBIN+0x800, VBIN+0xf74, REND+0x48 (+7) |
| 0x28_00000000 | Z28(вершины?) | VFD_FETCH[0].BASE x2 | R | VFD | 0x3a98c | 0x0000 | 0x28_00000000 | - | VBIN+0x34c, VBIN+0xac0 |
| 0x28_000065e8 | Z28(вершины?) | VFD_FETCH[1].BASE x2 | R | VFD | 0x343a4 | 0x65e8 | 0x28_00000000 | - | VPRE+0x3a0, VBIN+0x24 |
| 0x28_00006a08 | Z28(вершины?) | VFD_FETCH[1].BASE x1 | R | VFD | 0x33f84 | 0x6a08 | 0x28_00000000 | - | VBIN+0x714 |
| 0x28_00006a58 | Z28(вершины?) | VFD_FETCH[1].BASE x1 | R | VFD | 0x33f34 | 0x6a58 | 0x28_00000000 | - | VBIN+0xe88 |
| 0x28_0003b000 | Z28(вершины?) | VFD_FETCH[0].BASE x4 | R | VFD | 0x10 | 0xb000 | 0x28_00030000 | - | VPRE+0x390, VBIN+0x14, VBIN+0x704, VBIN+0xe78 |
| 0x29_00000000 | Z29(команды/состояния/шейдеры/UBO) | EVENT_WRITE CACHE_FLUSH_TS x2; EVENT_WRITE PC_CCU_FLUSH_DEPTH_TS? x1; EVENT_WRITE PC_CCU_FLUSH_COLOR_TS? x1 | W | RB/CCU/CP(ts write) | 0x4 | 0x0000 | 0x29_00000000 | - | IBOS+0x208, IBOS+0x3fc, IBOS+0x410, IBOS+0x438 |
| 0x29_00000008 | Z29(команды/состояния/шейдеры/UBO) | EVENT_WRITE PC_CCU_FLUSH_DEPTH_TS? x1; EVENT_WRITE PC_CCU_FLUSH_COLOR_TS? x1; CP_WAIT_MEM_GTE POLL_ADDR x1; EVENT_WRITE PC_CCU_RESOLVE_TS? x1 | R/W | CP(poll)/RB/CCU/CP(ts write) | 0x4 | 0x0008 | 0x29_00000000 | - | ASYN+0x184, ASYN+0x198, ASYN+0x1b4, IBOS+0x3d8 |
| 0x29_00062000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[3].ADDR x1; HLSQ_BINDLESS_BASE[3].ADDR x1 | R | SP/SP/HLSQ | - | 0x2000 | 0x29_00060000 | - | VPRE+0xaa8, VPRE+0xab4 |
| 0x29_00062780 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[3].ADDR x1; HLSQ_BINDLESS_BASE[3].ADDR x1 | R | SP/SP/HLSQ | - | 0x2780 | 0x29_00060000 | - | VBIN+0x30c, VBIN+0x318 |
| 0x29_00062f00 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[3].ADDR x1; HLSQ_BINDLESS_BASE[3].ADDR x1 | R | SP/SP/HLSQ | - | 0x2f00 | 0x29_00060000 | - | VBIN+0x6c4, VBIN+0x6d0 |
| 0x29_00063680 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[3].ADDR x1; HLSQ_BINDLESS_BASE[3].ADDR x1 | R | SP/SP/HLSQ | - | 0x3680 | 0x29_00060000 | - | VBIN+0xa80, VBIN+0xa8c |
| 0x29_0008c528 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0xc528 | 0x29_00080000 | - | REND+0x24 |
| 0x29_0008c57c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0xc57c | 0x29_00080000 | - | REND+0x18 |
| 0x29_0008c588 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0xc588 | 0x29_00080000 | - | PREA+0x2ec |
| 0x29_0008c5d4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0xc5d4 | 0x29_00080000 | - | PREA+0x358 |
| 0x29_0008c5f0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0xc5f0 | 0x29_00080000 | - | PREA+0x3ac |
| 0x29_0008c5f8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0x84 | 0xc5f8 | 0x29_00080000 | - | PREA+0x304 |
| 0x29_0008c67c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xcc | 0xc67c | 0x29_00080000 | - | PREA+0x310 |
| 0x29_0008c748 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 6 x1 | R | CP(state IB fetch) | 0x40 | 0xc748 | 0x29_00080000 | - | PREA+0x334 |
| 0x29_0008c788 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 7 x1 | R | CP(state IB fetch) | 0xd0 | 0xc788 | 0x29_00080000 | - | PREA+0x340 |
| 0x29_0008c858 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0xc858 | 0x29_00080000 | - | PREA+0x328 |
| 0x29_0008c938 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0x13c | 0xc938 | 0x29_00080000 | - | PREA+0x31c |
| 0x29_0008ca74 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0xca74 | 0x29_00080000 | - | PREA+0x3b8 |
| 0x29_0008ca7c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0xca7c | 0x29_00080000 | - | PREA+0x3c4 |
| 0x29_0008ca8c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x208 | 0xca8c | 0x29_00080000 | - | PREA+0x3a0 |
| 0x29_0008cc94 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x10c | 0xcc94 | 0x29_00080000 | - | PREA+0x34c |
| 0x29_0008cda0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 10 x1 | R | CP(state IB fetch) | 0x2a0 | 0xcda0 | 0x29_00080000 | - | PREA+0x364 |
| 0x29_0008d040 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0x84 | 0xd040 | 0x29_00080000 | - | PREA+0x394 |
| 0x29_0008d0c4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0xd0c4 | 0x29_00080000 | - | PREA+0x3d0 |
| 0x29_0008d0dc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0xd0dc | 0x29_00080000 | - | PREA+0x3dc |
| 0x29_0008d0fc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0xd0fc | 0x29_00080000 | - | PREA+0x3e8 |
| 0x29_0008d11c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0xd11c | 0x29_00080000 | - | PREA+0x3f4 |
| 0x29_0008d13c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0xd13c | 0x29_00080000 | - | PREA+0x400 |
| 0x29_0008d15c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0xd15c | 0x29_00080000 | - | PREA+0x40c |
| 0x29_0008d17c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0xd17c | 0x29_00080000 | - | PREA+0x37c |
| 0x29_0008d20c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 1 x1 | R | CP(state IB fetch) | 0x28 | 0xd20c | 0x29_00080000 | - | PREA+0x2f8 |
| 0x29_0008d234 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 11 x1 | R | CP(state IB fetch) | 0x50 | 0xd234 | 0x29_00080000 | - | PREA+0x370 |
| 0x29_0008d284 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0xd284 | 0x29_00080000 | - | PREA+0x388 |
| 0x29_0008d2a4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x1c | 0xd2a4 | 0x29_00080000 | - | REND+0x98 |
| 0x29_0008d2c0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0xd2c0 | 0x29_00080000 | - | REND+0xb0 |
| 0x29_0008d350 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0xd350 | 0x29_00080000 | - | REND+0x5c |
| 0x29_0008d39c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xc8 | 0xd39c | 0x29_00080000 | - | REND+0x74 |
| 0x29_0008d464 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0xd464 | 0x29_00080000 | - | REND+0x8c |
| 0x29_0008d544 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0xfc | 0xd544 | 0x29_00080000 | - | REND+0x80 |
| 0x29_0008d640 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0xd640 | 0x29_00080000 | - | REND+0x110 |
| 0x29_0008d660 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0xd660 | 0x29_00080000 | - | REND+0x11c |
| 0x29_0008d680 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0xd680 | 0x29_00080000 | - | REND+0x128 |
| 0x29_0008d6a0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0xd6a0 | 0x29_00080000 | - | REND+0x134 |
| 0x29_0008d6c0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0xd6c0 | 0x29_00080000 | - | REND+0x140 |
| 0x29_0008d6e0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0xd6e0 | 0x29_00080000 | - | REND+0xd4 |
| 0x29_0008d734 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0xd734 | 0x29_00080000 | - | REND+0xc8 |
| 0x29_0008d740 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0xd740 | 0x29_00080000 | - | REND+0xbc |
| 0x29_0008d760 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0xc | 0xd760 | 0x29_00080000 | - | REND+0x68 |
| 0x29_0008d76c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0xd76c | 0x29_00080000 | - | REND+0xa4 |
| 0x29_0008d788 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0xd788 | 0x29_00080000 | - | REND+0x104 |
| 0x29_0008d7a0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0xd7a0 | 0x29_00080000 | - | REND+0xf8 |
| 0x29_0008d7b0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0xd7b0 | 0x29_00080000 | - | REND+0xe0 |
| 0x29_0008d7b8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0xd7b8 | 0x29_00080000 | - | REND+0xec |
| 0x29_0008d7c0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x34 | 0xd7c0 | 0x29_00080000 | - | REND+0x1ac |
| 0x29_0008d7f4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0xd7f4 | 0x29_00080000 | - | REND+0x1c4 |
| 0x29_0008d884 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0xd884 | 0x29_00080000 | - | REND+0x170 |
| 0x29_0008d8d0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xcc | 0xd8d0 | 0x29_00080000 | - | REND+0x188 |
| 0x29_0008d99c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0xd99c | 0x29_00080000 | - | REND+0x1a0 |
| 0x29_0008da7c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0x13c | 0xda7c | 0x29_00080000 | - | REND+0x194 |
| 0x29_0008dbb8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0xdbb8 | 0x29_00080000 | - | REND+0x224 |
| 0x29_0008dbd8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0xdbd8 | 0x29_00080000 | - | REND+0x230 |
| 0x29_0008dbf8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0xdbf8 | 0x29_00080000 | - | REND+0x23c |
| 0x29_0008dc18 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0xdc18 | 0x29_00080000 | - | REND+0x248 |
| 0x29_0008dc38 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0xdc38 | 0x29_00080000 | - | REND+0x254 |
| 0x29_0008dc58 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0xdc58 | 0x29_00080000 | - | REND+0x1e8 |
| 0x29_0008dcac | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0xdcac | 0x29_00080000 | - | REND+0x1dc |
| 0x29_0008dcb8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0xdcb8 | 0x29_00080000 | - | REND+0x1d0 |
| 0x29_0008dcd8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0x18 | 0xdcd8 | 0x29_00080000 | - | REND+0x17c |
| 0x29_0008dcf0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0xdcf0 | 0x29_00080000 | - | REND+0x1b8 |
| 0x29_0008dd0c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0xdd0c | 0x29_00080000 | - | REND+0x218 |
| 0x29_0008dd24 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0xdd24 | 0x29_00080000 | - | REND+0x20c |
| 0x29_0008dd34 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0xdd34 | 0x29_00080000 | - | REND+0x1f4 |
| 0x29_0008dd3c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0xdd3c | 0x29_00080000 | - | REND+0x200 |
| 0x29_0008dd44 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x1c | 0xdd44 | 0x29_00080000 | - | REND+0x2d0 |
| 0x29_0008dd60 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0xdd60 | 0x29_00080000 | - | REND+0x2e8 |
| 0x29_0008ddf0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0xddf0 | 0x29_00080000 | - | REND+0x294 |
| 0x29_0008de3c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xc8 | 0xde3c | 0x29_00080000 | - | REND+0x2ac |
| 0x29_0008df04 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0xdf04 | 0x29_00080000 | - | REND+0x2c4 |
| 0x29_000a1000 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0xfc | 0x1000 | 0x29_000a0000 | - | REND+0x2b8 |
| 0x29_000a10fc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x10fc | 0x29_000a0000 | - | REND+0x348 |
| 0x29_000a111c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x111c | 0x29_000a0000 | - | REND+0x354 |
| 0x29_000a113c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x113c | 0x29_000a0000 | - | REND+0x360 |
| 0x29_000a115c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x115c | 0x29_000a0000 | - | REND+0x36c |
| 0x29_000a117c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x117c | 0x29_000a0000 | - | REND+0x378 |
| 0x29_000a119c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x119c | 0x29_000a0000 | - | REND+0x30c |
| 0x29_000a11f0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x11f0 | 0x29_000a0000 | - | REND+0x300 |
| 0x29_000a11fc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x11fc | 0x29_000a0000 | - | REND+0x2f4 |
| 0x29_000a121c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0xc | 0x121c | 0x29_000a0000 | - | REND+0x2a0 |
| 0x29_000a1228 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x1228 | 0x29_000a0000 | - | REND+0x2dc |
| 0x29_000a1244 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0x1244 | 0x29_000a0000 | - | REND+0x33c |
| 0x29_000a125c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x125c | 0x29_000a0000 | - | REND+0x330 |
| 0x29_000a126c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x126c | 0x29_000a0000 | - | REND+0x318 |
| 0x29_000a1274 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x1274 | 0x29_000a0000 | - | REND+0x324 |
| 0x29_000a127c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x34 | 0x127c | 0x29_000a0000 | - | REND+0x3e4 |
| 0x29_000a12b0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x12b0 | 0x29_000a0000 | - | REND+0x3fc |
| 0x29_000a1340 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0x1340 | 0x29_000a0000 | - | REND+0x3a8 |
| 0x29_000a138c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xcc | 0x138c | 0x29_000a0000 | - | REND+0x3c0 |
| 0x29_000a1458 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0x1458 | 0x29_000a0000 | - | REND+0x3d8 |
| 0x29_000a1538 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0x13c | 0x1538 | 0x29_000a0000 | - | REND+0x3cc |
| 0x29_000a1674 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x1674 | 0x29_000a0000 | - | REND+0x45c |
| 0x29_000a1694 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x1694 | 0x29_000a0000 | - | REND+0x468 |
| 0x29_000a16b4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x16b4 | 0x29_000a0000 | - | REND+0x474 |
| 0x29_000a16d4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x16d4 | 0x29_000a0000 | - | REND+0x480 |
| 0x29_000a16f4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x16f4 | 0x29_000a0000 | - | REND+0x48c |
| 0x29_000a1714 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x1714 | 0x29_000a0000 | - | REND+0x420 |
| 0x29_000a1768 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x1768 | 0x29_000a0000 | - | REND+0x414 |
| 0x29_000a1774 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x1774 | 0x29_000a0000 | - | REND+0x408 |
| 0x29_000a1794 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0x18 | 0x1794 | 0x29_000a0000 | - | REND+0x3b4 |
| 0x29_000a17ac | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x17ac | 0x29_000a0000 | - | REND+0x3f0 |
| 0x29_000a17c8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0x17c8 | 0x29_000a0000 | - | REND+0x450 |
| 0x29_000a17e0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x17e0 | 0x29_000a0000 | - | REND+0x444 |
| 0x29_000a17f0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x17f0 | 0x29_000a0000 | - | REND+0x42c |
| 0x29_000a17f8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x17f8 | 0x29_000a0000 | - | REND+0x438 |
| 0x29_000a1800 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x1c | 0x1800 | 0x29_000a0000 | - | REND+0x508 |
| 0x29_000a181c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x181c | 0x29_000a0000 | - | REND+0x520 |
| 0x29_000a18ac | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0x18ac | 0x29_000a0000 | - | REND+0x4cc |
| 0x29_000a18f8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xc8 | 0x18f8 | 0x29_000a0000 | - | REND+0x4e4 |
| 0x29_000a19c0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0x19c0 | 0x29_000a0000 | - | REND+0x4fc |
| 0x29_000a1aa0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0xfc | 0x1aa0 | 0x29_000a0000 | - | REND+0x4f0 |
| 0x29_000a1b9c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x1b9c | 0x29_000a0000 | - | REND+0x580 |
| 0x29_000a1bbc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x1bbc | 0x29_000a0000 | - | REND+0x58c |
| 0x29_000a1bdc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x1bdc | 0x29_000a0000 | - | REND+0x598 |
| 0x29_000a1bfc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x1bfc | 0x29_000a0000 | - | REND+0x5a4 |
| 0x29_000a1c1c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x1c1c | 0x29_000a0000 | - | REND+0x5b0 |
| 0x29_000a1c3c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x1c3c | 0x29_000a0000 | - | REND+0x544 |
| 0x29_000a1c90 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x1c90 | 0x29_000a0000 | - | REND+0x538 |
| 0x29_000a1c9c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x1c9c | 0x29_000a0000 | - | REND+0x52c |
| 0x29_000a1cbc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0xc | 0x1cbc | 0x29_000a0000 | - | REND+0x4d8 |
| 0x29_000a1cc8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x1cc8 | 0x29_000a0000 | - | REND+0x514 |
| 0x29_000a1ce4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0x1ce4 | 0x29_000a0000 | - | REND+0x574 |
| 0x29_000a1cfc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x1cfc | 0x29_000a0000 | - | REND+0x568 |
| 0x29_000a1d0c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x1d0c | 0x29_000a0000 | - | REND+0x550 |
| 0x29_000a1d14 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x1d14 | 0x29_000a0000 | - | REND+0x55c |
| 0x29_000a1d1c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x34 | 0x1d1c | 0x29_000a0000 | - | REND+0x61c |
| 0x29_000a1d50 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x1d50 | 0x29_000a0000 | - | REND+0x634 |
| 0x29_000a1de0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0x1de0 | 0x29_000a0000 | - | REND+0x5e0 |
| 0x29_000a1e2c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xcc | 0x1e2c | 0x29_000a0000 | - | REND+0x5f8 |
| 0x29_000a1ef8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0x1ef8 | 0x29_000a0000 | - | REND+0x610 |
| 0x29_000a1fd8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0x13c | 0x1fd8 | 0x29_000a0000 | - | REND+0x604 |
| 0x29_000a2114 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x2114 | 0x29_000a0000 | - | REND+0x694 |
| 0x29_000a2134 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x2134 | 0x29_000a0000 | - | REND+0x6a0 |
| 0x29_000a2154 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x2154 | 0x29_000a0000 | - | REND+0x6ac |
| 0x29_000a2174 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x2174 | 0x29_000a0000 | - | REND+0x6b8 |
| 0x29_000a2194 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x2194 | 0x29_000a0000 | - | REND+0x6c4 |
| 0x29_000a21b4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x21b4 | 0x29_000a0000 | - | REND+0x658 |
| 0x29_000a2208 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x2208 | 0x29_000a0000 | - | REND+0x64c |
| 0x29_000a2214 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x2214 | 0x29_000a0000 | - | REND+0x640 |
| 0x29_000a2234 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0x18 | 0x2234 | 0x29_000a0000 | - | REND+0x5ec |
| 0x29_000a224c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x224c | 0x29_000a0000 | - | REND+0x628 |
| 0x29_000a2268 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0x2268 | 0x29_000a0000 | - | REND+0x688 |
| 0x29_000a2280 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x2280 | 0x29_000a0000 | - | REND+0x67c |
| 0x29_000a2290 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x2290 | 0x29_000a0000 | - | REND+0x664 |
| 0x29_000a2298 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x2298 | 0x29_000a0000 | - | REND+0x670 |
| 0x29_000a22a0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x1c | 0x22a0 | 0x29_000a0000 | - | REND+0x740 |
| 0x29_000a22bc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x22bc | 0x29_000a0000 | - | REND+0x758 |
| 0x29_000a234c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0x234c | 0x29_000a0000 | - | REND+0x704 |
| 0x29_000a2398 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xc8 | 0x2398 | 0x29_000a0000 | - | REND+0x71c |
| 0x29_000a2460 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0x2460 | 0x29_000a0000 | - | REND+0x734 |
| 0x29_000a2540 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0xfc | 0x2540 | 0x29_000a0000 | - | REND+0x728 |
| 0x29_000a263c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x263c | 0x29_000a0000 | - | REND+0x7b8 |
| 0x29_000a265c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x265c | 0x29_000a0000 | - | REND+0x7c4 |
| 0x29_000a267c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x267c | 0x29_000a0000 | - | REND+0x7d0 |
| 0x29_000a269c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x269c | 0x29_000a0000 | - | REND+0x7dc |
| 0x29_000a26bc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x26bc | 0x29_000a0000 | - | REND+0x7e8 |
| 0x29_000a26dc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x26dc | 0x29_000a0000 | - | REND+0x77c |
| 0x29_000a2730 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x2730 | 0x29_000a0000 | - | REND+0x770 |
| 0x29_000a273c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x273c | 0x29_000a0000 | - | REND+0x764 |
| 0x29_000a275c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0xc | 0x275c | 0x29_000a0000 | - | REND+0x710 |
| 0x29_000a2768 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x2768 | 0x29_000a0000 | - | REND+0x74c |
| 0x29_000a2784 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0x2784 | 0x29_000a0000 | - | REND+0x7ac |
| 0x29_000a279c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x279c | 0x29_000a0000 | - | REND+0x7a0 |
| 0x29_000a27ac | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x27ac | 0x29_000a0000 | - | REND+0x788 |
| 0x29_000a27b4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x27b4 | 0x29_000a0000 | - | REND+0x794 |
| 0x29_000a27bc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x34 | 0x27bc | 0x29_000a0000 | - | REND+0x854 |
| 0x29_000a27f0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x27f0 | 0x29_000a0000 | - | REND+0x86c |
| 0x29_000a2880 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0x2880 | 0x29_000a0000 | - | REND+0x818 |
| 0x29_000a28cc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xcc | 0x28cc | 0x29_000a0000 | - | REND+0x830 |
| 0x29_000a2998 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0x2998 | 0x29_000a0000 | - | REND+0x848 |
| 0x29_000a2a78 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0x13c | 0x2a78 | 0x29_000a0000 | - | REND+0x83c |
| 0x29_000a2bb4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x2bb4 | 0x29_000a0000 | - | REND+0x8cc |
| 0x29_000a2bd4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x2bd4 | 0x29_000a0000 | - | REND+0x8d8 |
| 0x29_000a2bf4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x2bf4 | 0x29_000a0000 | - | REND+0x8e4 |
| 0x29_000a2c14 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x2c14 | 0x29_000a0000 | - | REND+0x8f0 |
| 0x29_000a2c34 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x2c34 | 0x29_000a0000 | - | REND+0x8fc |
| 0x29_000a2c54 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x2c54 | 0x29_000a0000 | - | REND+0x890 |
| 0x29_000a2ca8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x2ca8 | 0x29_000a0000 | - | REND+0x884 |
| 0x29_000a2cb4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x2cb4 | 0x29_000a0000 | - | REND+0x878 |
| 0x29_000a2cd4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0x18 | 0x2cd4 | 0x29_000a0000 | - | REND+0x824 |
| 0x29_000a2cec | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x2cec | 0x29_000a0000 | - | REND+0x860 |
| 0x29_000a2d08 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0x2d08 | 0x29_000a0000 | - | REND+0x8c0 |
| 0x29_000a2d20 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x2d20 | 0x29_000a0000 | - | REND+0x8b4 |
| 0x29_000a2d30 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x2d30 | 0x29_000a0000 | - | REND+0x89c |
| 0x29_000a2d38 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x2d38 | 0x29_000a0000 | - | REND+0x8a8 |
| 0x29_000a2d40 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x1c | 0x2d40 | 0x29_000a0000 | - | REND+0x978 |
| 0x29_000a2d5c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x2d5c | 0x29_000a0000 | - | REND+0x990 |
| 0x29_000a2dec | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0x2dec | 0x29_000a0000 | - | REND+0x93c |
| 0x29_000a2e38 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xc8 | 0x2e38 | 0x29_000a0000 | - | REND+0x954 |
| 0x29_000a2f00 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0x2f00 | 0x29_000a0000 | - | REND+0x96c |
| 0x29_000a2fe0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0xfc | 0x2fe0 | 0x29_000a0000 | - | REND+0x960 |
| 0x29_000a30dc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x30dc | 0x29_000a0000 | - | REND+0x9f0 |
| 0x29_000a30fc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x30fc | 0x29_000a0000 | - | REND+0x9fc |
| 0x29_000a311c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x311c | 0x29_000a0000 | - | REND+0xa08 |
| 0x29_000a313c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x313c | 0x29_000a0000 | - | REND+0xa14 |
| 0x29_000a315c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x315c | 0x29_000a0000 | - | REND+0xa20 |
| 0x29_000a317c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x317c | 0x29_000a0000 | - | REND+0x9b4 |
| 0x29_000a31d0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x31d0 | 0x29_000a0000 | - | REND+0x9a8 |
| 0x29_000a31dc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x31dc | 0x29_000a0000 | - | REND+0x99c |
| 0x29_000a31fc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0xc | 0x31fc | 0x29_000a0000 | - | REND+0x948 |
| 0x29_000a3208 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x3208 | 0x29_000a0000 | - | REND+0x984 |
| 0x29_000a3224 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0x3224 | 0x29_000a0000 | - | REND+0x9e4 |
| 0x29_000a323c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x323c | 0x29_000a0000 | - | REND+0x9d8 |
| 0x29_000a324c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x324c | 0x29_000a0000 | - | REND+0x9c0 |
| 0x29_000a3254 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x3254 | 0x29_000a0000 | - | REND+0x9cc |
| 0x29_000a325c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x34 | 0x325c | 0x29_000a0000 | - | REND+0xa8c |
| 0x29_000a3290 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x3290 | 0x29_000a0000 | - | REND+0xaa4 |
| 0x29_000a3320 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0x3320 | 0x29_000a0000 | - | REND+0xa50 |
| 0x29_000a336c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xcc | 0x336c | 0x29_000a0000 | - | REND+0xa68 |
| 0x29_000a3438 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0x3438 | 0x29_000a0000 | - | REND+0xa80 |
| 0x29_000a3518 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0x13c | 0x3518 | 0x29_000a0000 | - | REND+0xa74 |
| 0x29_000a3654 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x3654 | 0x29_000a0000 | - | REND+0xb04 |
| 0x29_000a3674 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x3674 | 0x29_000a0000 | - | REND+0xb10 |
| 0x29_000a3694 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x3694 | 0x29_000a0000 | - | REND+0xb1c |
| 0x29_000a36b4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x36b4 | 0x29_000a0000 | - | REND+0xb28 |
| 0x29_000a36d4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x36d4 | 0x29_000a0000 | - | REND+0xb34 |
| 0x29_000a36f4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x36f4 | 0x29_000a0000 | - | REND+0xac8 |
| 0x29_000a3748 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x3748 | 0x29_000a0000 | - | REND+0xabc |
| 0x29_000a3754 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x3754 | 0x29_000a0000 | - | REND+0xab0 |
| 0x29_000a3774 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0x18 | 0x3774 | 0x29_000a0000 | - | REND+0xa5c |
| 0x29_000a378c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x378c | 0x29_000a0000 | - | REND+0xa98 |
| 0x29_000a37a8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0x37a8 | 0x29_000a0000 | - | REND+0xaf8 |
| 0x29_000a37c0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x37c0 | 0x29_000a0000 | - | REND+0xaec |
| 0x29_000a37d0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x37d0 | 0x29_000a0000 | - | REND+0xad4 |
| 0x29_000a37d8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x37d8 | 0x29_000a0000 | - | REND+0xae0 |
| 0x29_000a37e0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x1c | 0x37e0 | 0x29_000a0000 | - | REND+0xbb0 |
| 0x29_000a37fc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x37fc | 0x29_000a0000 | - | REND+0xbc8 |
| 0x29_000a388c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0x388c | 0x29_000a0000 | - | REND+0xb74 |
| 0x29_000a38d8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xc8 | 0x38d8 | 0x29_000a0000 | - | REND+0xb8c |
| 0x29_000a39a0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0x39a0 | 0x29_000a0000 | - | REND+0xba4 |
| 0x29_000a3a80 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0xfc | 0x3a80 | 0x29_000a0000 | - | REND+0xb98 |
| 0x29_000a3b7c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x3b7c | 0x29_000a0000 | - | REND+0xc28 |
| 0x29_000a3b9c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x3b9c | 0x29_000a0000 | - | REND+0xc34 |
| 0x29_000a3bbc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x3bbc | 0x29_000a0000 | - | REND+0xc40 |
| 0x29_000a3bdc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x3bdc | 0x29_000a0000 | - | REND+0xc4c |
| 0x29_000a3bfc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x3bfc | 0x29_000a0000 | - | REND+0xc58 |
| 0x29_000a3c1c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x3c1c | 0x29_000a0000 | - | REND+0xbec |
| 0x29_000a3c70 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x3c70 | 0x29_000a0000 | - | REND+0xbe0 |
| 0x29_000a3c7c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x3c7c | 0x29_000a0000 | - | REND+0xbd4 |
| 0x29_000a3c9c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0xc | 0x3c9c | 0x29_000a0000 | - | REND+0xb80 |
| 0x29_000a3ca8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x3ca8 | 0x29_000a0000 | - | REND+0xbbc |
| 0x29_000a3cc4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0x3cc4 | 0x29_000a0000 | - | REND+0xc1c |
| 0x29_000a3cdc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x3cdc | 0x29_000a0000 | - | REND+0xc10 |
| 0x29_000a3cec | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x3cec | 0x29_000a0000 | - | REND+0xbf8 |
| 0x29_000a3cf4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x3cf4 | 0x29_000a0000 | - | REND+0xc04 |
| 0x29_000a3cfc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x34 | 0x3cfc | 0x29_000a0000 | - | REND+0xcc4 |
| 0x29_000a3d30 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x3d30 | 0x29_000a0000 | - | REND+0xcdc |
| 0x29_000a3dc0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0x3dc0 | 0x29_000a0000 | - | REND+0xc88 |
| 0x29_000a3e0c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xcc | 0x3e0c | 0x29_000a0000 | - | REND+0xca0 |
| 0x29_000a3ed8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0x3ed8 | 0x29_000a0000 | - | REND+0xcb8 |
| 0x29_000a3fb8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0x13c | 0x3fb8 | 0x29_000a0000 | - | REND+0xcac |
| 0x29_000a40f4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x40f4 | 0x29_000a0000 | - | REND+0xd3c |
| 0x29_000a4114 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x4114 | 0x29_000a0000 | - | REND+0xd48 |
| 0x29_000a4134 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x4134 | 0x29_000a0000 | - | REND+0xd54 |
| 0x29_000a4154 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x4154 | 0x29_000a0000 | - | REND+0xd60 |
| 0x29_000a4174 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x4174 | 0x29_000a0000 | - | REND+0xd6c |
| 0x29_000a4194 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x4194 | 0x29_000a0000 | - | REND+0xd00 |
| 0x29_000a41e8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x41e8 | 0x29_000a0000 | - | REND+0xcf4 |
| 0x29_000a41f4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x41f4 | 0x29_000a0000 | - | REND+0xce8 |
| 0x29_000a4214 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0x18 | 0x4214 | 0x29_000a0000 | - | REND+0xc94 |
| 0x29_000a422c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x422c | 0x29_000a0000 | - | REND+0xcd0 |
| 0x29_000a4248 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0x4248 | 0x29_000a0000 | - | REND+0xd30 |
| 0x29_000a4260 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x4260 | 0x29_000a0000 | - | REND+0xd24 |
| 0x29_000a4270 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x4270 | 0x29_000a0000 | - | REND+0xd0c |
| 0x29_000a4278 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x4278 | 0x29_000a0000 | - | REND+0xd18 |
| 0x29_000a4280 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x1c | 0x4280 | 0x29_000a0000 | - | REND+0xde8 |
| 0x29_000a429c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x429c | 0x29_000a0000 | - | REND+0xe00 |
| 0x29_000a432c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0x432c | 0x29_000a0000 | - | REND+0xdac |
| 0x29_000a4378 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xc8 | 0x4378 | 0x29_000a0000 | - | REND+0xdc4 |
| 0x29_000a4440 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0x4440 | 0x29_000a0000 | - | REND+0xddc |
| 0x29_000a4520 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0xfc | 0x4520 | 0x29_000a0000 | - | REND+0xdd0 |
| 0x29_000a461c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x461c | 0x29_000a0000 | - | REND+0xe60 |
| 0x29_000a463c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x463c | 0x29_000a0000 | - | REND+0xe6c |
| 0x29_000a465c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x465c | 0x29_000a0000 | - | REND+0xe78 |
| 0x29_000a467c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x467c | 0x29_000a0000 | - | REND+0xe84 |
| 0x29_000a469c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x469c | 0x29_000a0000 | - | REND+0xe90 |
| 0x29_000a46bc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x46bc | 0x29_000a0000 | - | REND+0xe24 |
| 0x29_000a4710 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x4710 | 0x29_000a0000 | - | REND+0xe18 |
| 0x29_000a471c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x471c | 0x29_000a0000 | - | REND+0xe0c |
| 0x29_000a473c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0xc | 0x473c | 0x29_000a0000 | - | REND+0xdb8 |
| 0x29_000a4748 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x4748 | 0x29_000a0000 | - | REND+0xdf4 |
| 0x29_000a4764 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0x4764 | 0x29_000a0000 | - | REND+0xe54 |
| 0x29_000a477c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x477c | 0x29_000a0000 | - | REND+0xe48 |
| 0x29_000a478c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x478c | 0x29_000a0000 | - | REND+0xe30 |
| 0x29_000a4794 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x4794 | 0x29_000a0000 | - | REND+0xe3c |
| 0x29_000a479c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x34 | 0x479c | 0x29_000a0000 | - | REND+0xefc |
| 0x29_000a47d0 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x47d0 | 0x29_000a0000 | - | REND+0xf14 |
| 0x29_000a4860 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0x4860 | 0x29_000a0000 | - | REND+0xec0 |
| 0x29_000a48ac | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0xcc | 0x48ac | 0x29_000a0000 | - | REND+0xed8 |
| 0x29_000a4978 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0x4978 | 0x29_000a0000 | - | REND+0xef0 |
| 0x29_000a4a58 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0x13c | 0x4a58 | 0x29_000a0000 | - | REND+0xee4 |
| 0x29_000a4b94 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x4b94 | 0x29_000a0000 | - | REND+0xf74 |
| 0x29_000a4bb4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x4bb4 | 0x29_000a0000 | - | REND+0xf80 |
| 0x29_000a4bd4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x4bd4 | 0x29_000a0000 | - | REND+0xf8c |
| 0x29_000a4bf4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x4bf4 | 0x29_000a0000 | - | REND+0xf98 |
| 0x29_000a4c14 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x4c14 | 0x29_000a0000 | - | REND+0xfa4 |
| 0x29_000a4c34 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x4c34 | 0x29_000a0000 | - | REND+0xf38 |
| 0x29_000a4c88 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x4c88 | 0x29_000a0000 | - | REND+0xf2c |
| 0x29_000a4c94 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x4c94 | 0x29_000a0000 | - | REND+0xf20 |
| 0x29_000a4cb4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0x18 | 0x4cb4 | 0x29_000a0000 | - | REND+0xecc |
| 0x29_000a4ccc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x4ccc | 0x29_000a0000 | - | REND+0xf08 |
| 0x29_000a4ce8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x1 | R | CP(state IB fetch) | 0x18 | 0x4ce8 | 0x29_000a0000 | - | REND+0xf68 |
| 0x29_000a4d00 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x4d00 | 0x29_000a0000 | - | REND+0xf5c |
| 0x29_000a4d10 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x4d10 | 0x29_000a0000 | - | REND+0xf44 |
| 0x29_000a4d18 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x4d18 | 0x29_000a0000 | - | REND+0xf50 |
| 0x29_000aa000 | Z29(команды/состояния/шейдеры/UBO) | CP_START_BIN PREFIX_ADDR x1 | R | CP(prefix IB fetch) | 0x80 | 0xa000 | 0x29_000a0000 | - | IBOS+0x274 |
| 0x29_00152000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0xb24 | 0x2000 | 0x29_00150000 | - | IBOS+0x90 |
| 0x29_00239000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x1c0 | 0x9000 | 0x29_00230000 | - | IBOS+0x18 |
| 0x29_002d7000 | Z29(команды/состояния/шейдеры/UBO) | SP_VS_OBJ_START x2; LOAD_STATE6 INDIRECT ST6_SHADER SB6_VS_SHADER x2 | R | CP/HLSQ(state load)/SP | - | 0x7000 | 0x29_002d0000 | - | VBIN+0x170, VBIN+0x180, VBIN+0x8e4, VBIN+0x8f4 |
| 0x29_002d8000 | Z29(команды/состояния/шейдеры/UBO) | LOAD_STATE6 DIRECT UBO[18] SB6_VS_SHADER x2 | R | SP(UBO fetch) | 0x10000 | 0x8000 | 0x29_002d0000 | - | VBIN+0x1a8, VBIN+0x91c |
| 0x29_002ecc00 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[4].ADDR x1; HLSQ_BINDLESS_BASE[4].ADDR x1 | R | SP/SP/HLSQ | - | 0xcc00 | 0x29_002e0000 | - | VPRE+0xac8, VPRE+0xad4 |
| 0x29_002ecd80 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[4].ADDR x1; HLSQ_BINDLESS_BASE[4].ADDR x1 | R | SP/SP/HLSQ | - | 0xcd80 | 0x29_002e0000 | - | VBIN+0x32c, VBIN+0x338 |
| 0x29_002ecf00 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[4].ADDR x1; HLSQ_BINDLESS_BASE[4].ADDR x1 | R | SP/SP/HLSQ | - | 0xcf00 | 0x29_002e0000 | - | VBIN+0x6e4, VBIN+0x6f0 |
| 0x29_002ed080 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[4].ADDR x1; HLSQ_BINDLESS_BASE[4].ADDR x1 | R | SP/SP/HLSQ | - | 0xd080 | 0x29_002e0000 | - | VBIN+0xaa0, VBIN+0xaac |
| 0x29_002ed200 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[4].ADDR x1; HLSQ_BINDLESS_BASE[4].ADDR x1 | R | SP/SP/HLSQ | - | 0xd200 | 0x29_002e0000 | - | VBIN+0xe58, VBIN+0xe64 |
| 0x29_00321000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x110 | 0x1000 | 0x29_00320000 | - | IBOS+0x284 |
| 0x29_00342000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x110 | 0x2000 | 0x29_00340000 | - | IBOS+0x33c |
| 0x29_00384000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[0].ADDR x1; HLSQ_BINDLESS_BASE[0].ADDR x1 | R | SP/SP/HLSQ | - | 0x4000 | 0x29_00380000 | - | VPRE+0xa48, VPRE+0xa54 |
| 0x29_00388000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[0].ADDR x1; HLSQ_BINDLESS_BASE[0].ADDR x1 | R | SP/SP/HLSQ | - | 0x8000 | 0x29_00380000 | - | VBIN+0x2ac, VBIN+0x2b8 |
| 0x29_0038c000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[0].ADDR x1; HLSQ_BINDLESS_BASE[0].ADDR x1 | R | SP/SP/HLSQ | - | 0xc000 | 0x29_00380000 | - | VBIN+0x664, VBIN+0x670 |
| 0x29_00390000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[0].ADDR x1; HLSQ_BINDLESS_BASE[0].ADDR x1 | R | SP/SP/HLSQ | - | 0x0000 | 0x29_00390000 | - | VBIN+0xa20, VBIN+0xa2c |
| 0x29_00394000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[0].ADDR x1; HLSQ_BINDLESS_BASE[0].ADDR x1 | R | SP/SP/HLSQ | - | 0x4000 | 0x29_00390000 | - | VBIN+0xdd8, VBIN+0xde4 |
| 0x29_003ad000 | Z29(команды/состояния/шейдеры/UBO) | SP_VS_OBJ_START x3; LOAD_STATE6 INDIRECT ST6_SHADER SB6_VS_SHADER x3 | R | CP/HLSQ(state load)/SP | - | 0xd000 | 0x29_003a0000 | - | VPRE+0x334, VPRE+0x344, VBIN+0x528, VBIN+0x538 (+2) |
| 0x29_003ae000 | Z29(команды/состояния/шейдеры/UBO) | LOAD_STATE6 DIRECT UBO[18] SB6_VS_SHADER x3 | R | SP(UBO fetch) | 0x10000 | 0xe000 | 0x29_003a0000 | - | VPRE+0x36c, VBIN+0x560, VBIN+0xcd4 |
| 0x29_00414000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x8e8c | 0x4000 | 0x29_00410000 | - | IBOS+0x1e8 |
| 0x29_00435000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x41c | 0x5000 | 0x29_00430000 | - | IBOS+0x29c |
| 0x29_00466000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[1].ADDR x1; HLSQ_BINDLESS_BASE[1].ADDR x1 | R | SP/SP/HLSQ | - | 0x6000 | 0x29_00460000 | - | VPRE+0xa68, VPRE+0xa74 |
| 0x29_00468000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[1].ADDR x1; HLSQ_BINDLESS_BASE[1].ADDR x1 | R | SP/SP/HLSQ | - | 0x8000 | 0x29_00460000 | - | VBIN+0x2cc, VBIN+0x2d8 |
| 0x29_0046a000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[1].ADDR x1; HLSQ_BINDLESS_BASE[1].ADDR x1 | R | SP/SP/HLSQ | - | 0xa000 | 0x29_00460000 | - | VBIN+0x684, VBIN+0x690 |
| 0x29_0046c000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[1].ADDR x1; HLSQ_BINDLESS_BASE[1].ADDR x1 | R | SP/SP/HLSQ | - | 0xc000 | 0x29_00460000 | - | VBIN+0xa40, VBIN+0xa4c |
| 0x29_0046e000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[1].ADDR x1; HLSQ_BINDLESS_BASE[1].ADDR x1 | R | SP/SP/HLSQ | - | 0xe000 | 0x29_00460000 | - | VBIN+0xdf8, VBIN+0xe04 |
| 0x29_004ff000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[2].ADDR x1; HLSQ_BINDLESS_BASE[2].ADDR x1 | R | SP/SP/HLSQ | - | 0xf000 | 0x29_004f0000 | - | VPRE+0xa88, VPRE+0xa94 |
| 0x29_004ff800 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[2].ADDR x1; HLSQ_BINDLESS_BASE[2].ADDR x1 | R | SP/SP/HLSQ | - | 0xf800 | 0x29_004f0000 | - | VBIN+0x2ec, VBIN+0x2f8 |
| 0x29_00500000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[2].ADDR x1; HLSQ_BINDLESS_BASE[2].ADDR x1 | R | SP/SP/HLSQ | - | 0x0000 | 0x29_00500000 | - | VBIN+0x6a4, VBIN+0x6b0 |
| 0x29_00500800 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[2].ADDR x1; HLSQ_BINDLESS_BASE[2].ADDR x1 | R | SP/SP/HLSQ | - | 0x0800 | 0x29_00500000 | - | VBIN+0xa60, VBIN+0xa6c |
| 0x29_00501000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[2].ADDR x1; HLSQ_BINDLESS_BASE[2].ADDR x1 | R | SP/SP/HLSQ | - | 0x1000 | 0x29_00500000 | - | VBIN+0xe18, VBIN+0xe24 |
| 0x29_0051c000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[3].ADDR x1; HLSQ_BINDLESS_BASE[3].ADDR x1 | R | SP/SP/HLSQ | - | 0xc000 | 0x29_00510000 | - | VBIN+0xe38, VBIN+0xe44 |
| 0x29_0060d000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x2a84 | 0xd000 | 0x29_00600000 | - | IBOS+0x304 |
| 0x29_0062e010 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x2 | R | CP(IB fetch) | 0x1fc | 0xe010 | 0x29_00620000 | - | IBOS+0x1d8, IBOS+0x2c4 |
| 0x29_0071f000 | Z29(команды/состояния/шейдеры/UBO) | VSC_DRAW_STRM_ADDRESS x1 | W | VSC/CP | - | 0xf000 | 0x29_00710000 | - | IBOS+0x1a0 |
| 0x29_00f17800 | Z29(команды/состояния/шейдеры/UBO) | VSC_DRAW_STRM_SIZE_ADDRESS x1 | W | VSC/CP | - | 0x7800 | 0x29_00f10000 | - | IBOS+0xf4 |
| 0x29_00f18000 | Z29(команды/состояния/шейдеры/UBO) | VSC_PRIM_STRM_ADDRESS x1 | W | VSC/CP | - | 0x8000 | 0x29_00f10000 | - | IBOS+0x18c |

## SET_DRAW_STATE группы (адрес, размер dw, IB)

- 0x29_0008c528  21 dw  DX11 REND
- 0x29_0008c57c  3 dw  DX11 REND
- 0x29_0008c588  19 dw  DX11 PREA
- 0x29_0008c5d4  7 dw  DX11 PREA
- 0x29_0008c5f0  2 dw  DX11 PREA
- 0x29_0008c5f8  33 dw  DX11 PREA
- 0x29_0008c67c  51 dw  DX11 PREA
- 0x29_0008c748  16 dw  DX11 PREA
- 0x29_0008c788  52 dw  DX11 PREA
- 0x29_0008c858  56 dw  DX11 PREA
- 0x29_0008c938  79 dw  DX11 PREA
- 0x29_0008ca74  2 dw  DX11 PREA
- 0x29_0008ca7c  4 dw  DX11 PREA
- 0x29_0008ca8c  130 dw  DX11 PREA
- 0x29_0008cc94  67 dw  DX11 PREA
- 0x29_0008cda0  168 dw  DX11 PREA
- 0x29_0008d040  33 dw  DX11 PREA
- 0x29_0008d0c4  6 dw  DX11 PREA
- 0x29_0008d0dc  8 dw  DX11 PREA
- 0x29_0008d0fc  8 dw  DX11 PREA
- 0x29_0008d11c  8 dw  DX11 PREA
- 0x29_0008d13c  8 dw  DX11 PREA
- 0x29_0008d15c  8 dw  DX11 PREA
- 0x29_0008d17c  36 dw  DX11 PREA
- 0x29_0008d20c  10 dw  DX11 PREA
- 0x29_0008d234  20 dw  DX11 PREA
- 0x29_0008d284  8 dw  DX11 PREA
- 0x29_0008d2a4  7 dw  DX11 REND
- 0x29_0008d2c0  36 dw  DX11 REND
- 0x29_0008d350  19 dw  DX11 REND
- 0x29_0008d39c  50 dw  DX11 REND
- 0x29_0008d464  56 dw  DX11 REND
- 0x29_0008d544  63 dw  DX11 REND
- 0x29_0008d640  8 dw  DX11 REND
- 0x29_0008d660  8 dw  DX11 REND
- 0x29_0008d680  8 dw  DX11 REND
- 0x29_0008d6a0  8 dw  DX11 REND
- 0x29_0008d6c0  8 dw  DX11 REND
- 0x29_0008d6e0  21 dw  DX11 REND
- 0x29_0008d734  3 dw  DX11 REND
- 0x29_0008d740  8 dw  DX11 REND
- 0x29_0008d760  3 dw  DX11 REND
- 0x29_0008d76c  7 dw  DX11 REND
- 0x29_0008d788  6 dw  DX11 REND
- 0x29_0008d7a0  4 dw  DX11 REND
- 0x29_0008d7b0  2 dw  DX11 REND
- 0x29_0008d7b8  2 dw  DX11 REND
- 0x29_0008d7c0  13 dw  DX11 REND
- 0x29_0008d7f4  36 dw  DX11 REND
- 0x29_0008d884  19 dw  DX11 REND
- 0x29_0008d8d0  51 dw  DX11 REND
- 0x29_0008d99c  56 dw  DX11 REND
- 0x29_0008da7c  79 dw  DX11 REND
- 0x29_0008dbb8  8 dw  DX11 REND
- 0x29_0008dbd8  8 dw  DX11 REND
- 0x29_0008dbf8  8 dw  DX11 REND
- 0x29_0008dc18  8 dw  DX11 REND
- 0x29_0008dc38  8 dw  DX11 REND
- 0x29_0008dc58  21 dw  DX11 REND
- 0x29_0008dcac  3 dw  DX11 REND
- 0x29_0008dcb8  8 dw  DX11 REND
- 0x29_0008dcd8  6 dw  DX11 REND
- 0x29_0008dcf0  7 dw  DX11 REND
- 0x29_0008dd0c  6 dw  DX11 REND
- 0x29_0008dd24  4 dw  DX11 REND
- 0x29_0008dd34  2 dw  DX11 REND
- 0x29_0008dd3c  2 dw  DX11 REND
- 0x29_0008dd44  7 dw  DX11 REND
- 0x29_0008dd60  36 dw  DX11 REND
- 0x29_0008ddf0  19 dw  DX11 REND
- 0x29_0008de3c  50 dw  DX11 REND
- 0x29_0008df04  56 dw  DX11 REND
- 0x29_000a1000  63 dw  DX11 REND
- 0x29_000a10fc  8 dw  DX11 REND
- 0x29_000a111c  8 dw  DX11 REND
- 0x29_000a113c  8 dw  DX11 REND
- 0x29_000a115c  8 dw  DX11 REND
- 0x29_000a117c  8 dw  DX11 REND
- 0x29_000a119c  21 dw  DX11 REND
- 0x29_000a11f0  3 dw  DX11 REND
- 0x29_000a11fc  8 dw  DX11 REND
- 0x29_000a121c  3 dw  DX11 REND
- 0x29_000a1228  7 dw  DX11 REND
- 0x29_000a1244  6 dw  DX11 REND
- 0x29_000a125c  4 dw  DX11 REND
- 0x29_000a126c  2 dw  DX11 REND
- 0x29_000a1274  2 dw  DX11 REND
- 0x29_000a127c  13 dw  DX11 REND
- 0x29_000a12b0  36 dw  DX11 REND
- 0x29_000a1340  19 dw  DX11 REND
- 0x29_000a138c  51 dw  DX11 REND
- 0x29_000a1458  56 dw  DX11 REND
- 0x29_000a1538  79 dw  DX11 REND
- 0x29_000a1674  8 dw  DX11 REND
- 0x29_000a1694  8 dw  DX11 REND
- 0x29_000a16b4  8 dw  DX11 REND
- 0x29_000a16d4  8 dw  DX11 REND
- 0x29_000a16f4  8 dw  DX11 REND
- 0x29_000a1714  21 dw  DX11 REND
- 0x29_000a1768  3 dw  DX11 REND
- 0x29_000a1774  8 dw  DX11 REND
- 0x29_000a1794  6 dw  DX11 REND
- 0x29_000a17ac  7 dw  DX11 REND
- 0x29_000a17c8  6 dw  DX11 REND
- 0x29_000a17e0  4 dw  DX11 REND
- 0x29_000a17f0  2 dw  DX11 REND
- 0x29_000a17f8  2 dw  DX11 REND
- 0x29_000a1800  7 dw  DX11 REND
- 0x29_000a181c  36 dw  DX11 REND
- 0x29_000a18ac  19 dw  DX11 REND
- 0x29_000a18f8  50 dw  DX11 REND
- 0x29_000a19c0  56 dw  DX11 REND
- 0x29_000a1aa0  63 dw  DX11 REND
- 0x29_000a1b9c  8 dw  DX11 REND
- 0x29_000a1bbc  8 dw  DX11 REND
- 0x29_000a1bdc  8 dw  DX11 REND
- 0x29_000a1bfc  8 dw  DX11 REND
- 0x29_000a1c1c  8 dw  DX11 REND
- 0x29_000a1c3c  21 dw  DX11 REND
- 0x29_000a1c90  3 dw  DX11 REND
- 0x29_000a1c9c  8 dw  DX11 REND
- 0x29_000a1cbc  3 dw  DX11 REND
- 0x29_000a1cc8  7 dw  DX11 REND
- 0x29_000a1ce4  6 dw  DX11 REND
- 0x29_000a1cfc  4 dw  DX11 REND
- 0x29_000a1d0c  2 dw  DX11 REND
- 0x29_000a1d14  2 dw  DX11 REND
- 0x29_000a1d1c  13 dw  DX11 REND
- 0x29_000a1d50  36 dw  DX11 REND
- 0x29_000a1de0  19 dw  DX11 REND
- 0x29_000a1e2c  51 dw  DX11 REND
- 0x29_000a1ef8  56 dw  DX11 REND
- 0x29_000a1fd8  79 dw  DX11 REND
- 0x29_000a2114  8 dw  DX11 REND
- 0x29_000a2134  8 dw  DX11 REND
- 0x29_000a2154  8 dw  DX11 REND
- 0x29_000a2174  8 dw  DX11 REND
- 0x29_000a2194  8 dw  DX11 REND
- 0x29_000a21b4  21 dw  DX11 REND
- 0x29_000a2208  3 dw  DX11 REND
- 0x29_000a2214  8 dw  DX11 REND
- 0x29_000a2234  6 dw  DX11 REND
- 0x29_000a224c  7 dw  DX11 REND
- 0x29_000a2268  6 dw  DX11 REND
- 0x29_000a2280  4 dw  DX11 REND
- 0x29_000a2290  2 dw  DX11 REND
- 0x29_000a2298  2 dw  DX11 REND
- 0x29_000a22a0  7 dw  DX11 REND
- 0x29_000a22bc  36 dw  DX11 REND
- 0x29_000a234c  19 dw  DX11 REND
- 0x29_000a2398  50 dw  DX11 REND
- 0x29_000a2460  56 dw  DX11 REND
- 0x29_000a2540  63 dw  DX11 REND
- 0x29_000a263c  8 dw  DX11 REND
- 0x29_000a265c  8 dw  DX11 REND
- 0x29_000a267c  8 dw  DX11 REND
- 0x29_000a269c  8 dw  DX11 REND
- 0x29_000a26bc  8 dw  DX11 REND
- 0x29_000a26dc  21 dw  DX11 REND
- 0x29_000a2730  3 dw  DX11 REND
- 0x29_000a273c  8 dw  DX11 REND
- 0x29_000a275c  3 dw  DX11 REND
- 0x29_000a2768  7 dw  DX11 REND
- 0x29_000a2784  6 dw  DX11 REND
- 0x29_000a279c  4 dw  DX11 REND
- 0x29_000a27ac  2 dw  DX11 REND
- 0x29_000a27b4  2 dw  DX11 REND
- 0x29_000a27bc  13 dw  DX11 REND
- 0x29_000a27f0  36 dw  DX11 REND
- 0x29_000a2880  19 dw  DX11 REND
- 0x29_000a28cc  51 dw  DX11 REND
- 0x29_000a2998  56 dw  DX11 REND
- 0x29_000a2a78  79 dw  DX11 REND
- 0x29_000a2bb4  8 dw  DX11 REND
- 0x29_000a2bd4  8 dw  DX11 REND
- 0x29_000a2bf4  8 dw  DX11 REND
- 0x29_000a2c14  8 dw  DX11 REND
- 0x29_000a2c34  8 dw  DX11 REND
- 0x29_000a2c54  21 dw  DX11 REND
- 0x29_000a2ca8  3 dw  DX11 REND
- 0x29_000a2cb4  8 dw  DX11 REND
- 0x29_000a2cd4  6 dw  DX11 REND
- 0x29_000a2cec  7 dw  DX11 REND
- 0x29_000a2d08  6 dw  DX11 REND
- 0x29_000a2d20  4 dw  DX11 REND
- 0x29_000a2d30  2 dw  DX11 REND
- 0x29_000a2d38  2 dw  DX11 REND
- 0x29_000a2d40  7 dw  DX11 REND
- 0x29_000a2d5c  36 dw  DX11 REND
- 0x29_000a2dec  19 dw  DX11 REND
- 0x29_000a2e38  50 dw  DX11 REND
- 0x29_000a2f00  56 dw  DX11 REND
- 0x29_000a2fe0  63 dw  DX11 REND
- 0x29_000a30dc  8 dw  DX11 REND
- 0x29_000a30fc  8 dw  DX11 REND
- 0x29_000a311c  8 dw  DX11 REND
- 0x29_000a313c  8 dw  DX11 REND
- 0x29_000a315c  8 dw  DX11 REND
- 0x29_000a317c  21 dw  DX11 REND
- 0x29_000a31d0  3 dw  DX11 REND
- 0x29_000a31dc  8 dw  DX11 REND
- 0x29_000a31fc  3 dw  DX11 REND
- 0x29_000a3208  7 dw  DX11 REND
- 0x29_000a3224  6 dw  DX11 REND
- 0x29_000a323c  4 dw  DX11 REND
- 0x29_000a324c  2 dw  DX11 REND
- 0x29_000a3254  2 dw  DX11 REND
- 0x29_000a325c  13 dw  DX11 REND
- 0x29_000a3290  36 dw  DX11 REND
- 0x29_000a3320  19 dw  DX11 REND
- 0x29_000a336c  51 dw  DX11 REND
- 0x29_000a3438  56 dw  DX11 REND
- 0x29_000a3518  79 dw  DX11 REND
- 0x29_000a3654  8 dw  DX11 REND
- 0x29_000a3674  8 dw  DX11 REND
- 0x29_000a3694  8 dw  DX11 REND
- 0x29_000a36b4  8 dw  DX11 REND
- 0x29_000a36d4  8 dw  DX11 REND
- 0x29_000a36f4  21 dw  DX11 REND
- 0x29_000a3748  3 dw  DX11 REND
- 0x29_000a3754  8 dw  DX11 REND
- 0x29_000a3774  6 dw  DX11 REND
- 0x29_000a378c  7 dw  DX11 REND
- 0x29_000a37a8  6 dw  DX11 REND
- 0x29_000a37c0  4 dw  DX11 REND
- 0x29_000a37d0  2 dw  DX11 REND
- 0x29_000a37d8  2 dw  DX11 REND
- 0x29_000a37e0  7 dw  DX11 REND
- 0x29_000a37fc  36 dw  DX11 REND
- 0x29_000a388c  19 dw  DX11 REND
- 0x29_000a38d8  50 dw  DX11 REND
- 0x29_000a39a0  56 dw  DX11 REND
- 0x29_000a3a80  63 dw  DX11 REND
- 0x29_000a3b7c  8 dw  DX11 REND
- 0x29_000a3b9c  8 dw  DX11 REND
- 0x29_000a3bbc  8 dw  DX11 REND
- 0x29_000a3bdc  8 dw  DX11 REND
- 0x29_000a3bfc  8 dw  DX11 REND
- 0x29_000a3c1c  21 dw  DX11 REND
- 0x29_000a3c70  3 dw  DX11 REND
- 0x29_000a3c7c  8 dw  DX11 REND
- 0x29_000a3c9c  3 dw  DX11 REND
- 0x29_000a3ca8  7 dw  DX11 REND
- 0x29_000a3cc4  6 dw  DX11 REND
- 0x29_000a3cdc  4 dw  DX11 REND
- 0x29_000a3cec  2 dw  DX11 REND
- 0x29_000a3cf4  2 dw  DX11 REND
- 0x29_000a3cfc  13 dw  DX11 REND
- 0x29_000a3d30  36 dw  DX11 REND
- 0x29_000a3dc0  19 dw  DX11 REND
- 0x29_000a3e0c  51 dw  DX11 REND
- 0x29_000a3ed8  56 dw  DX11 REND
- 0x29_000a3fb8  79 dw  DX11 REND
- 0x29_000a40f4  8 dw  DX11 REND
- 0x29_000a4114  8 dw  DX11 REND
- 0x29_000a4134  8 dw  DX11 REND
- 0x29_000a4154  8 dw  DX11 REND
- 0x29_000a4174  8 dw  DX11 REND
- 0x29_000a4194  21 dw  DX11 REND
- 0x29_000a41e8  3 dw  DX11 REND
- 0x29_000a41f4  8 dw  DX11 REND
- 0x29_000a4214  6 dw  DX11 REND
- 0x29_000a422c  7 dw  DX11 REND
- 0x29_000a4248  6 dw  DX11 REND
- 0x29_000a4260  4 dw  DX11 REND
- 0x29_000a4270  2 dw  DX11 REND
- 0x29_000a4278  2 dw  DX11 REND
- 0x29_000a4280  7 dw  DX11 REND
- 0x29_000a429c  36 dw  DX11 REND
- 0x29_000a432c  19 dw  DX11 REND
- 0x29_000a4378  50 dw  DX11 REND
- 0x29_000a4440  56 dw  DX11 REND
- 0x29_000a4520  63 dw  DX11 REND
- 0x29_000a461c  8 dw  DX11 REND
- 0x29_000a463c  8 dw  DX11 REND
- 0x29_000a465c  8 dw  DX11 REND
- 0x29_000a467c  8 dw  DX11 REND
- 0x29_000a469c  8 dw  DX11 REND
- 0x29_000a46bc  21 dw  DX11 REND
- 0x29_000a4710  3 dw  DX11 REND
- 0x29_000a471c  8 dw  DX11 REND
- 0x29_000a473c  3 dw  DX11 REND
- 0x29_000a4748  7 dw  DX11 REND
- 0x29_000a4764  6 dw  DX11 REND
- 0x29_000a477c  4 dw  DX11 REND
- 0x29_000a478c  2 dw  DX11 REND
- 0x29_000a4794  2 dw  DX11 REND
- 0x29_000a479c  13 dw  DX11 REND
- 0x29_000a47d0  36 dw  DX11 REND
- 0x29_000a4860  19 dw  DX11 REND
- 0x29_000a48ac  51 dw  DX11 REND
- 0x29_000a4978  56 dw  DX11 REND
- 0x29_000a4a58  79 dw  DX11 REND
- 0x29_000a4b94  8 dw  DX11 REND
- 0x29_000a4bb4  8 dw  DX11 REND
- 0x29_000a4bd4  8 dw  DX11 REND
- 0x29_000a4bf4  8 dw  DX11 REND
- 0x29_000a4c14  8 dw  DX11 REND
- 0x29_000a4c34  21 dw  DX11 REND
- 0x29_000a4c88  3 dw  DX11 REND
- 0x29_000a4c94  8 dw  DX11 REND
- 0x29_000a4cb4  6 dw  DX11 REND
- 0x29_000a4ccc  7 dw  DX11 REND
- 0x29_000a4ce8  6 dw  DX11 REND
- 0x29_000a4d00  4 dw  DX11 REND
- 0x29_000a4d10  2 dw  DX11 REND
- 0x29_000a4d18  2 dw  DX11 REND

## Объединённые экстенты групп (для дочитывания)

- 0x29_0008c528 .. 0x29_0008dfe4 (6844 B, групп: 72)
- 0x29_000a1000 .. 0x29_000a4d20 (15648 B, групп: 235)
