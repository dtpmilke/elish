# e1cy: полная таблица адресов (сгенерировано ibdec.py)

| адрес | зона | регистр/пакет (кол-во) | R/W | блок GPU [г] | размер B | addr & 0xFFFF | addr & ~0xFFFF | флаги проверки | где (IB-тег+смещение байт) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0x24_023f4000 | Z24(поверхности) | RB_2D_DST x1 | W | RB/CCU | - | 0x4000 | 0x24_023f0000 | - | ASYN+0x394 |
| 0x24_03381000 | Z24(поверхности) | RB_2D_DST x1 | W | RB/CCU | - | 0x1000 | 0x24_03380000 | - | ASYN+0x134 |
| 0x24_04976000 | Z24(поверхности) | RB_2D_DST x1 | W | RB/CCU | - | 0x6000 | 0x24_04970000 | FLOOR64K_IN_FREED,WIN64K_OVERLAPS_FREED,FLOOR64K==FAR | ASYN+0x264 |
| 0x24_0497c000 | Z24(поверхности) | RB_BLIT_FLAG_DST x2 | W | RB/CCU | - | 0xc000 | 0x24_04970000 | FLOOR64K_IN_FREED,WIN64K_OVERLAPS_FREED,FLOOR64K==FAR | LOAD+0xd4, STOR+0xd4 |
| 0x24_0497e000 | Z24(поверхности) | RB_BLIT_DST x2 | W | RB/CCU | - | 0xe000 | 0x24_04970000 | FLOOR64K_IN_FREED,WIN64K_OVERLAPS_FREED,FLOOR64K==FAR | LOAD+0xe8, STOR+0xe8 |
| 0x27_00000000 | Z27(индексы?) | DRAW_INDX_OFFSET INDX_BASE (SRC=DMA) x2 | R | PC/VFD(index fetch) | 0x3e80 | 0x0000 | 0x27_00000000 | - | REND+0x12c, REND+0x210 |
| 0x28_0007a000 | Z28(вершины?) | VFD_FETCH[0].BASE x1 | R | VFD | 0x27100 | 0xa000 | 0x28_00070000 | - | VPRE+0x350 |
| 0x29_002ad000 | Z29(команды/состояния/шейдеры/UBO) | EVENT_WRITE CACHE_FLUSH_TS x6; EVENT_WRITE PC_CCU_FLUSH_DEPTH_TS? x5; EVENT_WRITE PC_CCU_FLUSH_COLOR_TS? x5 | W | RB/CCU/CP(ts write) | 0x4 | 0xd000 | 0x29_002a0000 | - | IBOS+0x208, IBOS+0x3ac, IBOS+0x3c0, IBOS+0x3e8 (+12) |
| 0x29_002ad008 | Z29(команды/состояния/шейдеры/UBO) | EVENT_WRITE PC_CCU_FLUSH_DEPTH_TS? x3; EVENT_WRITE PC_CCU_FLUSH_COLOR_TS? x3; CP_WAIT_MEM_GTE POLL_ADDR x3; EVENT_WRITE PC_CCU_RESOLVE_TS? x1 | R/W | CP(poll)/RB/CCU/CP(ts write) | 0x4 | 0xd008 | 0x29_002a0000 | - | ASYN+0x184, ASYN+0x198, ASYN+0x1b4, ASYN+0x2b4 (+6) |
| 0x29_00308400 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[4].ADDR x1; HLSQ_BINDLESS_BASE[4].ADDR x1 | R | SP/SP/HLSQ | - | 0x8400 | 0x29_00300000 | - | VPRE+0xa88, VPRE+0xa94 |
| 0x29_00350498 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 11 x2 | R | CP(state IB fetch) | 0x50 | 0x0498 | 0x29_00350000 | - | PREA+0x370, REND+0x78 |
| 0x29_003504e8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x2c | 0x04e8 | 0x29_00350000 | - | REND+0x54 |
| 0x29_00350514 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x2 | R | CP(state IB fetch) | 0x4c | 0x0514 | 0x29_00350000 | - | PREA+0x2ec, REND+0x18 |
| 0x29_00350560 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x2 | R | CP(state IB fetch) | 0x8c | 0x0560 | 0x29_00350000 | - | PREA+0x310, REND+0x30 |
| 0x29_003505ec | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x2 | R | CP(state IB fetch) | 0xe0 | 0x05ec | 0x29_00350000 | - | PREA+0x328, REND+0x48 |
| 0x29_003506cc | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x2 | R | CP(state IB fetch) | 0x108 | 0x06cc | 0x29_00350000 | - | PREA+0x31c, REND+0x3c |
| 0x29_003507d4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x2 | R | CP(state IB fetch) | 0x20 | 0x07d4 | 0x29_00350000 | - | PREA+0x3dc, REND+0xd8 |
| 0x29_003507f4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x2 | R | CP(state IB fetch) | 0x20 | 0x07f4 | 0x29_00350000 | - | PREA+0x3e8, REND+0xe4 |
| 0x29_00350814 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x2 | R | CP(state IB fetch) | 0x20 | 0x0814 | 0x29_00350000 | - | PREA+0x3f4, REND+0xf0 |
| 0x29_00350834 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x2 | R | CP(state IB fetch) | 0x20 | 0x0834 | 0x29_00350000 | - | PREA+0x400, REND+0xfc |
| 0x29_00350854 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x2 | R | CP(state IB fetch) | 0x20 | 0x0854 | 0x29_00350000 | - | PREA+0x40c, REND+0x108 |
| 0x29_00350874 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x54 | 0x0874 | 0x29_00350000 | - | REND+0x9c |
| 0x29_003508c8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 10 x1 | R | CP(state IB fetch) | 0x48 | 0x08c8 | 0x29_00350000 | - | REND+0x6c |
| 0x29_00350910 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0xc | 0x0910 | 0x29_00350000 | - | REND+0x90 |
| 0x29_0035091c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x2 | R | CP(state IB fetch) | 0x20 | 0x091c | 0x29_00350000 | - | PREA+0x388, REND+0x84 |
| 0x29_0035093c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0x14 | 0x093c | 0x29_00350000 | - | REND+0x24 |
| 0x29_00350950 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x2 | R | CP(state IB fetch) | 0x1c | 0x0950 | 0x29_00350000 | - | PREA+0x358, REND+0x60 |
| 0x29_0035096c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 20 x2 | R | CP(state IB fetch) | 0x18 | 0x096c | 0x29_00350000 | - | PREA+0x3d0, REND+0xcc |
| 0x29_00350984 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x2 | R | CP(state IB fetch) | 0x10 | 0x0984 | 0x29_00350000 | - | PREA+0x3c4, REND+0xc0 |
| 0x29_00350994 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x2 | R | CP(state IB fetch) | 0x8 | 0x0994 | 0x29_00350000 | - | PREA+0x3ac, REND+0xa8 |
| 0x29_0035099c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x2 | R | CP(state IB fetch) | 0x8 | 0x099c | 0x29_00350000 | - | PREA+0x3b8, REND+0xb4 |
| 0x29_003509a4 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0x84 | 0x09a4 | 0x29_00350000 | - | PREA+0x304 |
| 0x29_00350a28 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 6 x1 | R | CP(state IB fetch) | 0x40 | 0x0a28 | 0x29_00350000 | - | PREA+0x334 |
| 0x29_00350a68 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 7 x1 | R | CP(state IB fetch) | 0xd0 | 0x0a68 | 0x29_00350000 | - | PREA+0x340 |
| 0x29_00350b38 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 15 x1 | R | CP(state IB fetch) | 0x208 | 0x0b38 | 0x29_00350000 | - | PREA+0x3a0 |
| 0x29_00350d40 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 8 x1 | R | CP(state IB fetch) | 0x10c | 0x0d40 | 0x29_00350000 | - | PREA+0x34c |
| 0x29_00350e4c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 10 x1 | R | CP(state IB fetch) | 0x2a0 | 0x0e4c | 0x29_00350000 | - | PREA+0x364 |
| 0x29_003510ec | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 14 x1 | R | CP(state IB fetch) | 0x84 | 0x10ec | 0x29_00350000 | - | PREA+0x394 |
| 0x29_00351170 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x1170 | 0x29_00350000 | - | PREA+0x37c |
| 0x29_00351200 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 1 x1 | R | CP(state IB fetch) | 0x28 | 0x1200 | 0x29_00350000 | - | PREA+0x2f8 |
| 0x29_00351228 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 12 x1 | R | CP(state IB fetch) | 0x90 | 0x1228 | 0x29_00350000 | - | REND+0x188 |
| 0x29_003512b8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 0 x1 | R | CP(state IB fetch) | 0x4c | 0x12b8 | 0x29_00350000 | - | REND+0x140 |
| 0x29_00351304 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 3 x1 | R | CP(state IB fetch) | 0x8c | 0x1304 | 0x29_00350000 | - | REND+0x158 |
| 0x29_00351390 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 5 x1 | R | CP(state IB fetch) | 0xe0 | 0x1390 | 0x29_00350000 | - | REND+0x170 |
| 0x29_00351470 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 4 x1 | R | CP(state IB fetch) | 0x108 | 0x1470 | 0x29_00350000 | - | REND+0x164 |
| 0x29_00351578 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 21 x1 | R | CP(state IB fetch) | 0x20 | 0x1578 | 0x29_00350000 | - | REND+0x1c4 |
| 0x29_00351598 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 22 x1 | R | CP(state IB fetch) | 0x20 | 0x1598 | 0x29_00350000 | - | REND+0x1d0 |
| 0x29_003515b8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 23 x1 | R | CP(state IB fetch) | 0x20 | 0x15b8 | 0x29_00350000 | - | REND+0x1dc |
| 0x29_003515d8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 24 x1 | R | CP(state IB fetch) | 0x20 | 0x15d8 | 0x29_00350000 | - | REND+0x1e8 |
| 0x29_003515f8 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 25 x1 | R | CP(state IB fetch) | 0x20 | 0x15f8 | 0x29_00350000 | - | REND+0x1f4 |
| 0x29_00351618 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 13 x1 | R | CP(state IB fetch) | 0x20 | 0x1618 | 0x29_00350000 | - | REND+0x194 |
| 0x29_00351638 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 2 x1 | R | CP(state IB fetch) | 0x14 | 0x1638 | 0x29_00350000 | - | REND+0x14c |
| 0x29_0035164c | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 9 x1 | R | CP(state IB fetch) | 0x1c | 0x164c | 0x29_00350000 | - | REND+0x17c |
| 0x29_00351668 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 19 x1 | R | CP(state IB fetch) | 0x10 | 0x1668 | 0x29_00350000 | - | REND+0x1b8 |
| 0x29_00351678 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 17 x1 | R | CP(state IB fetch) | 0x8 | 0x1678 | 0x29_00350000 | - | REND+0x1a0 |
| 0x29_00351680 | Z29(команды/состояния/шейдеры/UBO) | SET_DRAW_STATE group 18 x1 | R | CP(state IB fetch) | 0x8 | 0x1680 | 0x29_00350000 | - | REND+0x1ac |
| 0x29_00357000 | Z29(команды/состояния/шейдеры/UBO) | CP_START_BIN PREFIX_ADDR x1 | R | CP(prefix IB fetch) | 0x80 | 0x7000 | 0x29_00350000 | - | IBOS+0x274 |
| 0x29_00407504 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x758 | 0x7504 | 0x29_00400000 | - | IBOS+0x1e8 |
| 0x29_004c5000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x420 | 0x5000 | 0x29_004c0000 | - | IBOS+0x18 |
| 0x29_005f3000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x120 | 0x3000 | 0x29_005f0000 | - | IBOS+0x284 |
| 0x29_00614000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x120 | 0x4000 | 0x29_00610000 | - | IBOS+0x33c |
| 0x29_00657000 | Z29(команды/состояния/шейдеры/UBO) | SP_VS_OBJ_START x1; LOAD_STATE6 INDIRECT ST6_SHADER SB6_VS_SHADER x1 | R | CP/HLSQ(state load)/SP | - | 0x7000 | 0x29_00650000 | - | VPRE+0x334, VPRE+0x344 |
| 0x29_006de010 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x2 | R | CP(IB fetch) | 0x1fc | 0xe010 | 0x29_006d0000 | - | IBOS+0x1d8, IBOS+0x2c4 |
| 0x29_006de20c | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x1fc | 0xe20c | 0x29_006d0000 | - | IBOS+0x4fc |
| 0x29_006de408 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x1fc | 0xe408 | 0x29_006d0000 | - | IBOS+0x6bc |
| 0x29_006de604 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x1fc | 0xe604 | 0x29_006d0000 | - | IBOS+0x87c |
| 0x29_006de800 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x1fc | 0xe800 | 0x29_006d0000 | - | IBOS+0xa3c |
| 0x29_0083d000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0xae4 | 0xd000 | 0x29_00830000 | - | IBOS+0x90 |
| 0x29_0085e000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x21c | 0xe000 | 0x29_00850000 | - | IBOS+0x304 |
| 0x29_0085e21c | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x218 | 0xe21c | 0x29_00850000 | - | IBOS+0x53c |
| 0x29_0085e434 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x134 | 0xe434 | 0x29_00850000 | - | IBOS+0x6fc |
| 0x29_0085e568 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x134 | 0xe568 | 0x29_00850000 | - | IBOS+0x8bc |
| 0x29_0085e69c | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x134 | 0xe69c | 0x29_00850000 | - | IBOS+0xa7c |
| 0x29_01b59000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[0].ADDR x1; HLSQ_BINDLESS_BASE[0].ADDR x1 | R | SP/SP/HLSQ | - | 0x9000 | 0x29_01b50000 | - | VPRE+0xa08, VPRE+0xa14 |
| 0x29_01b79300 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[3].ADDR x1; HLSQ_BINDLESS_BASE[3].ADDR x1 | R | SP/SP/HLSQ | - | 0x9300 | 0x29_01b70000 | - | VPRE+0xa68, VPRE+0xa74 |
| 0x29_01b8d000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[1].ADDR x1; HLSQ_BINDLESS_BASE[1].ADDR x1 | R | SP/SP/HLSQ | - | 0xd000 | 0x29_01b80000 | - | VPRE+0xa28, VPRE+0xa34 |
| 0x29_01bbe000 | Z29(команды/состояния/шейдеры/UBO) | SP_BINDLESS_BASE[2].ADDR x1; HLSQ_BINDLESS_BASE[2].ADDR x1 | R | SP/SP/HLSQ | - | 0xe000 | 0x29_01bb0000 | - | VPRE+0xa48, VPRE+0xa54 |
| 0x29_01f1d000 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x41c | 0xd000 | 0x29_01f10000 | - | IBOS+0x29c |
| 0x29_01f1d41c | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x40c | 0xd41c | 0x29_01f10000 | - | IBOS+0x4d4 |
| 0x29_01f1d828 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x40c | 0xd828 | 0x29_01f10000 | - | IBOS+0x694 |
| 0x29_01f1dc34 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x40c | 0xdc34 | 0x29_01f10000 | - | IBOS+0x854 |
| 0x29_01f1e040 | Z29(команды/состояния/шейдеры/UBO) | CP_INDIRECT_BUFFER x1 | R | CP(IB fetch) | 0x40c | 0xe040 | 0x29_01f10000 | - | IBOS+0xa14 |
| 0x29_02022000 | Z29(команды/состояния/шейдеры/UBO) | VSC_DRAW_STRM_ADDRESS x1 | W | VSC/CP | - | 0x2000 | 0x29_02020000 | - | IBOS+0x1a0 |
| 0x29_0281a800 | Z29(команды/состояния/шейдеры/UBO) | VSC_DRAW_STRM_SIZE_ADDRESS x1 | W | VSC/CP | - | 0xa800 | 0x29_02810000 | - | IBOS+0xf4 |
| 0x29_0281b000 | Z29(команды/состояния/шейдеры/UBO) | VSC_PRIM_STRM_ADDRESS x1 | W | VSC/CP | - | 0xb000 | 0x29_02810000 | - | IBOS+0x18c |

## SET_DRAW_STATE группы (адрес, размер dw, IB)

- 0x29_00350498  20 dw  DX11 PREA
- 0x29_00350498  20 dw  DX11 REND
- 0x29_003504e8  11 dw  DX11 REND
- 0x29_00350514  19 dw  DX11 PREA
- 0x29_00350514  19 dw  DX11 REND
- 0x29_00350560  35 dw  DX11 PREA
- 0x29_00350560  35 dw  DX11 REND
- 0x29_003505ec  56 dw  DX11 PREA
- 0x29_003505ec  56 dw  DX11 REND
- 0x29_003506cc  66 dw  DX11 PREA
- 0x29_003506cc  66 dw  DX11 REND
- 0x29_003507d4  8 dw  DX11 PREA
- 0x29_003507d4  8 dw  DX11 REND
- 0x29_003507f4  8 dw  DX11 PREA
- 0x29_003507f4  8 dw  DX11 REND
- 0x29_00350814  8 dw  DX11 PREA
- 0x29_00350814  8 dw  DX11 REND
- 0x29_00350834  8 dw  DX11 PREA
- 0x29_00350834  8 dw  DX11 REND
- 0x29_00350854  8 dw  DX11 PREA
- 0x29_00350854  8 dw  DX11 REND
- 0x29_00350874  21 dw  DX11 REND
- 0x29_003508c8  18 dw  DX11 REND
- 0x29_00350910  3 dw  DX11 REND
- 0x29_0035091c  8 dw  DX11 PREA
- 0x29_0035091c  8 dw  DX11 REND
- 0x29_0035093c  5 dw  DX11 REND
- 0x29_00350950  7 dw  DX11 PREA
- 0x29_00350950  7 dw  DX11 REND
- 0x29_0035096c  6 dw  DX11 PREA
- 0x29_0035096c  6 dw  DX11 REND
- 0x29_00350984  4 dw  DX11 PREA
- 0x29_00350984  4 dw  DX11 REND
- 0x29_00350994  2 dw  DX11 PREA
- 0x29_00350994  2 dw  DX11 REND
- 0x29_0035099c  2 dw  DX11 PREA
- 0x29_0035099c  2 dw  DX11 REND
- 0x29_003509a4  33 dw  DX11 PREA
- 0x29_00350a28  16 dw  DX11 PREA
- 0x29_00350a68  52 dw  DX11 PREA
- 0x29_00350b38  130 dw  DX11 PREA
- 0x29_00350d40  67 dw  DX11 PREA
- 0x29_00350e4c  168 dw  DX11 PREA
- 0x29_003510ec  33 dw  DX11 PREA
- 0x29_00351170  36 dw  DX11 PREA
- 0x29_00351200  10 dw  DX11 PREA
- 0x29_00351228  36 dw  DX11 REND
- 0x29_003512b8  19 dw  DX11 REND
- 0x29_00351304  35 dw  DX11 REND
- 0x29_00351390  56 dw  DX11 REND
- 0x29_00351470  66 dw  DX11 REND
- 0x29_00351578  8 dw  DX11 REND
- 0x29_00351598  8 dw  DX11 REND
- 0x29_003515b8  8 dw  DX11 REND
- 0x29_003515d8  8 dw  DX11 REND
- 0x29_003515f8  8 dw  DX11 REND
- 0x29_00351618  8 dw  DX11 REND
- 0x29_00351638  5 dw  DX11 REND
- 0x29_0035164c  7 dw  DX11 REND
- 0x29_00351668  4 dw  DX11 REND
- 0x29_00351678  2 dw  DX11 REND
- 0x29_00351680  2 dw  DX11 REND

## Объединённые экстенты групп (для дочитывания)

- 0x29_00350498 .. 0x29_00351688 (4592 B, групп: 62)
