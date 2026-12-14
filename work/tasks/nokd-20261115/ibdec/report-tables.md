<<<ib_e1cz>>>
| # | вид | GPU VA | PA (дамп) | declared dw | снято dw | % снято | тег NOP | пакетов | примечание |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | IB1 | 0x29_00218000 | 0xd9271000 | 275 | 275 | 100.0 | DX11 IBOS | 98 |  |
| 1 | IB2 | 0x29_00239000 | 0xdda71000 | 112 | 112 | 100.0 | DX11 ASYN | 36 |  |
| 2 | IB2 | 0x29_00152000 | 0xa7c91000 | 713 | 713 | 100.0 | DX11 VPRE | 127 |  |
| 3 | IB2 | 0x29_0062e010 | 0x1912ee010 | 127 | 127 | 100.0 | - | 30 | без NOP-тега: похоже на группу состояния (IB вызывается дважды) |
| 4 | IB2 | 0x29_00414000 | 0xcac98000 | 9123 | 1024 | 11.2 | DX11 VBIN | 314 | СНЯТ ТОЛЬКО НАЧАЛЬНЫЙ БЛОК; остаток 8099 dw = 32396 B |
| 5 | IB2 | 0x29_00321000 | 0xa7c95000 | 68 | 68 | 100.0 | DX11 LOAD | 29 |  |
| 6 | IB2 | 0x29_00435000 | 0x150b99000 | 263 | 263 | 100.0 | DX11 PREA | 82 |  |
| 7 | IB2 | 0x29_0062e010 | 0x1912ee010 | 127 | 127 | 100.0 | - | 30 | без NOP-тега: похоже на группу состояния (IB вызывается дважды) |
| 8 | IB2 | 0x29_0060d000 | 0x14d6cc000 | 2721 | 1024 | 37.6 | DX11 REND | 60 | СНЯТ ТОЛЬКО НАЧАЛЬНЫЙ БЛОК; остаток 1697 dw = 6788 B; последний пакет +0xfdc (op 0x43 cnt=60) обрезан: есть 8 из 60 dw |
| 9 | IB2 | 0x29_00342000 | 0xe4c96000 | 68 | 68 | 100.0 | DX11 STOR | 29 |  |

<<<fam_e1cz>>>
| семейство (регистр/пакет) | записей | уникальных адресов | зоны | R/W | блок [г] | мин..макс адрес | в 0x24-диапазонах E1cz/E1cy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CP_INDIRECT_BUFFER | 9 | 8 | 0x29 | R | CP(IB fetch) | 0x29_00152000 .. 0x29_0062e010 | floor64K в снятом: 0 |
| RB_2D_DST | 1 | 1 | 0x24 | W | RB/CCU | 0x24_0048c000 | floor64K в снятом: 1 |
| EVENT_WRITE PC_CCU_FLUSH_DEPTH_TS? | 2 | 2 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_00000000 .. 0x29_00000008 | floor64K в снятом: 0 |
| EVENT_WRITE PC_CCU_FLUSH_COLOR_TS? | 2 | 2 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_00000000 .. 0x29_00000008 | floor64K в снятом: 0 |
| CP_WAIT_MEM_GTE POLL_ADDR | 1 | 1 | 0x29 | R | CP(poll) | 0x29_00000008 | floor64K в снятом: 0 |
| SP_VS_OBJ_START | 5 | 2 | 0x29 | R | SP | 0x29_002d7000 .. 0x29_003ad000 | floor64K в снятом: 0 |
| LOAD_STATE6 INDIRECT ST6_SHADER SB6_VS_SHADER | 5 | 2 | 0x29 | R | CP/HLSQ(state load) | 0x29_002d7000 .. 0x29_003ad000 | floor64K в снятом: 0 |
| LOAD_STATE6 DIRECT UBO[i] SB6_VS_SHADER | 5 | 2 | 0x29 | R | SP(UBO fetch) | 0x29_002d8000 .. 0x29_003ae000 | floor64K в снятом: 0 |
| VFD_FETCH[i].BASE | 10 | 5 | 0x28 | R | VFD | 0x28_00000000 .. 0x28_0003b000 | floor64K в снятом: 0 |
| SP_BINDLESS_BASE[i].ADDR | 25 | 25 | 0x29 | R | SP | 0x29_00062000 .. 0x29_0051c000 | floor64K в снятом: 0 |
| HLSQ_BINDLESS_BASE[i].ADDR | 25 | 25 | 0x29 | R | SP/HLSQ | 0x29_00062000 .. 0x29_0051c000 | floor64K в снятом: 0 |
| VSC_DRAW_STRM_SIZE_ADDRESS | 1 | 1 | 0x29 | W | VSC/CP | 0x29_00f17800 | floor64K в снятом: 0 |
| VSC_PRIM_STRM_ADDRESS | 1 | 1 | 0x29 | W | VSC/CP | 0x29_00f18000 | floor64K в снятом: 0 |
| VSC_DRAW_STRM_ADDRESS | 1 | 1 | 0x29 | W | VSC/CP | 0x29_0071f000 | floor64K в снятом: 0 |
| RB_MRT[i].BASE | 2 | 1 | 0x24 | W | RB/CCU | 0x24_0048c000 | floor64K в снятом: 1 |
| DRAW_INDX_OFFSET INDX_BASE (SRC=DMA) | 11 | 1 | 0x27 | R | PC/VFD(index fetch) | 0x27_00000000 | floor64K в снятом: 0 |
| EVENT_WRITE CACHE_FLUSH_TS | 2 | 1 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_00000000 | floor64K в снятом: 0 |
| CP_START_BIN PREFIX_ADDR | 1 | 1 | 0x29 | R | CP(prefix IB fetch) | 0x29_000aa000 | floor64K в снятом: 0 |
| RB_BLIT_DST | 2 | 1 | 0x24 | W | RB/CCU | 0x24_0048c000 | floor64K в снятом: 1 |
| SET_DRAW_STATE group N | 307 | 307 | 0x29 | R | CP(state IB fetch) | 0x29_0008c528 .. 0x29_000a4d18 | floor64K в снятом: 0 |
| EVENT_WRITE PC_CCU_RESOLVE_TS? | 1 | 1 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_00000008 | floor64K в снятом: 0 |

<<<blit_e1cz>>>
**2D-блит #1: e1cz IB2 0x29_00239000 +0x174 (пакет CP_BLIT, op=3 SCALE)**

- RB_2D_BLIT_CNTL=0x00f00280: ROTATE=ROTATE_0 SOLID_COLOR COLOR_FORMAT=FMT6_A8_UNORM MASK=0xf IFMT=R2D_RAW
- RB_2D_DST_INFO=0x302: формат=FMT6_A8_UNORM, тайлинг=TILE6_3, FLAGS(UBWC)=0, SRGB=0
- RB_2D_DST=0x24_0048c000 (кратность 64 КиБ: НЕТ; addr&0xFFFF=0xc000); PITCH=1792 B (raw 0x1c << 6)
- прямоугольник назначения GRAS_2D_DST_TL/BR (BR включительно): X 856..1590, Y 318..388 = 735x71 px; bpp=1
- [г консервативно] тайлинг TILE6_3: строки округлены до 32 -> [0x24_0050a000, 0x24_00542000) (229376 B)
- FLAGS: RB_2D_DST_FLAGS(0x8c20..) в пакетах НЕ записывается (блок 0x8c17 cnt=9 покрывает 0x8c17..0x8c1f); FLAGS-бит INFO=0; плоскости PLANE1/2=0x00_00000000/0x00_00000000 (нулевые)
- источник: SOLID_COLOR=1 -> источник НЕ читается (заливка цветом C0..C3=0x0,0x0,0x0,0x0); SP_PS_2D_SRC_INFO=0x0, SP_PS_2D_SRC=0x00_00000000, SIZE=0x0, PITCH raw 0x0, SP_PS_2D_SRC_FLAGS=0x00_00000000; SRC_TL/BR X/Y=[0, 0, 0, 0]
- SP_2D_DST_FORMAT(0xacc0)=0x0000f181
- окно CCU 64 КиБ: [0x24_00480000, 0x24_00490000); страниц до RB_2D_DST внутри окна: 12; FAR 0x24_00480000; floor64K(RB_2D_DST)==FAR: ДА; floor64K в диапазоне снятом [0x24_00407000..0x24_0048bfff]: ДА


<<<rblit_e1cz>>>
| IB (тег) | пакет | RB_BLIT_INFO | DST_INFO (формат/тайл/FLAGS) | RB_BLIT_DST | PITCH B | FLAG_DST | SCISSOR TL..BR | охват по строкам [г] | addr&0xFFFF | floor64K | флаги проверки |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0x29_00321000 DX11 LOAD | +0x108 CP_EVENT_WRITE BLIT | 0x203 [UNK0 GMEM UNK8=0x2] | 0x103 [TILE_MODE=TILE6_3 COLOR_FORMAT=FMT6_A8_UNORM] | 0x24_0048c000 | 1792 | 0x00_00000000 | (0,0)..(1727,1631) | [0x24_0048c000, 0x24_00756000) | 0xc000 | 0x24_00480000 | FLOOR64K_IN_FREED,WIN64K_OVERLAPS_FREED,FLOOR64K==FAR |
| 0x29_00342000 DX11 STOR | +0x108 CP_EVENT_WRITE BLIT | 0x200 [UNK8=0x2] | 0x103 [TILE_MODE=TILE6_3 COLOR_FORMAT=FMT6_A8_UNORM] | 0x24_0048c000 | 1792 | 0x00_00000000 | (0,0)..(1727,1631) | [0x24_0048c000, 0x24_00756000) | 0xc000 | 0x24_00480000 | FLOOR64K_IN_FREED,WIN64K_OVERLAPS_FREED,FLOOR64K==FAR |

<<<tails_e1cz>>>
- **IB1 0x29_00218000 (DX11 IBOS)**:
  - +0x41c CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
  - +0x424 CP_WAIT_FOR_IDLE(0x26) cnt=0
  - +0x428 CP_SKIP_IB2_ENABLE_GLOBAL(0x1d) cnt=1
  - +0x430 CP_EVENT_WRITE(0x46) cnt=4 EVENT=CACHE_FLUSH_TS ADDR=0x29_00000000
  - +0x444 CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
- **IB2 0x29_00239000 (DX11 ASYN)**:
  - +0x174 CP_BLIT(0x2c) cnt=1
  - +0x17c CP_EVENT_WRITE(0x46) cnt=4 EVENT=PC_CCU_FLUSH_DEPTH_TS? ADDR=0x29_00000008
  - +0x190 CP_EVENT_WRITE(0x46) cnt=4 EVENT=PC_CCU_FLUSH_COLOR_TS? ADDR=0x29_00000008
  - +0x1a4 CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
  - +0x1ac CP_UNK_A6XX_14(0x14) cnt=4
- **IB2 0x29_00152000 (DX11 VPRE)**:
  - +0xaf4 PKT4 reg 0x8100 GRAS_LRZ_CNTL cnt=1
  - +0xafc PKT4 reg 0xa00e VFD_INDEX_OFFSET cnt=1
  - +0xb04 PKT4 reg 0xa00f VFD_INSTANCE_START_OFFSET cnt=1
  - +0xb0c CP_UNKNOWN_1A(0x1a) cnt=1
  - +0xb14 CP_SET_DRAW_STATE(0x43) cnt=3
- **IB2 0x29_0062e010 (без тега)**:
  - +0x1bc PKT4 reg 0x8900 RB_DEPTH_FLAG_BUFFER_BASE cnt=3
  - +0x1cc PKT4 reg 0x8881 RB_STENCIL_INFO cnt=1
  - +0x1d4 PKT4 reg 0x8098 GRAS_SU_DEPTH_BUFFER_INFO cnt=1
  - +0x1dc PKT4 reg 0x8103 GRAS_LRZ_BUFFER_BASE cnt=5
  - +0x1f4 PKT4 reg 0x8102 GRAS_2D_BLIT_INFO cnt=1
- **IB2 0x29_00414000 (DX11 VBIN)** [СНЯТ ЧАСТИЧНО: хвост снятого фрагмента, НЕ конец IB]:
  - +0xfd8 PKT4 reg 0xa863 SP_DS_CONFIG cnt=1
  - +0xfe0 PKT4 reg 0xa894 SP_GS_CONFIG cnt=1
  - +0xfe8 PKT4 reg 0xa824 SP_VS_INSTRLEN cnt=1
  - +0xff0 PKT4 reg 0xa822 SP_VS_TEX_COUNT cnt=1
  - +0xff8 PKT4 reg 0x8001 GRAS_VS_CL_CNTL cnt=1
- **IB2 0x29_00321000 (DX11 LOAD)**:
  - +0x0d0 PKT4 reg 0x88d7 RB_BLIT_DST_INFO cnt=5
  - +0x0e8 PKT4 reg 0x88d5 RB_MSAA_CNTL cnt=2
  - +0x0f4 PKT4 reg 0x88d0 RB_UNKNOWN_88D0 cnt=1
  - +0x0fc PKT4 reg 0x88d1 RB_BLIT_SCISSOR_TL cnt=2
  - +0x108 CP_EVENT_WRITE(0x46) cnt=1 EVENT=BLIT
- **IB2 0x29_00435000 (DX11 PREA)**:
  - +0x2c4 CP_UNKNOWN_1A(0x1a) cnt=1
  - +0x2cc CP_SET_DRAW_STATE(0x43) cnt=3
  - +0x2dc CP_SET_MODE(0x63) cnt=1
  - +0x2e4 CP_SET_DRAW_STATE(0x43) cnt=75
  - +0x414 CP_SET_MODE(0x63) cnt=1
- **IB2 0x29_0062e010 (без тега)**:
  - +0x1bc PKT4 reg 0x8900 RB_DEPTH_FLAG_BUFFER_BASE cnt=3
  - +0x1cc PKT4 reg 0x8881 RB_STENCIL_INFO cnt=1
  - +0x1d4 PKT4 reg 0x8098 GRAS_SU_DEPTH_BUFFER_INFO cnt=1
  - +0x1dc PKT4 reg 0x8103 GRAS_LRZ_BUFFER_BASE cnt=5
  - +0x1f4 PKT4 reg 0x8102 GRAS_2D_BLIT_INFO cnt=1
- **IB2 0x29_0060d000 (DX11 REND)** [СНЯТ ЧАСТИЧНО: хвост снятого фрагмента, НЕ конец IB]:
  - +0xea8 CP_DRAW_INDX_OFFSET(0x38) cnt=3 DRAW
  - +0xeb8 CP_SET_DRAW_STATE(0x43) cnt=60
  - +0xfac PKT4 reg 0xa00e VFD_INDEX_OFFSET cnt=1
  - +0xfb4 PKT4 reg 0xa00f VFD_INSTANCE_START_OFFSET cnt=1
  - +0xfbc CP_DRAW_INDX_OFFSET(0x38) cnt=7 DRAW
  - (после снятого фрагмента: обрезанный пакет (1015, 67, 60, 8))
- **IB2 0x29_00342000 (DX11 STOR)**:
  - +0x0d0 PKT4 reg 0x88d7 RB_BLIT_DST_INFO cnt=5
  - +0x0e8 PKT4 reg 0x88d5 RB_MSAA_CNTL cnt=2
  - +0x0f4 PKT4 reg 0x88d0 RB_UNKNOWN_88D0 cnt=1
  - +0x0fc PKT4 reg 0x88d1 RB_BLIT_SCISSOR_TL cnt=2
  - +0x108 CP_EVENT_WRITE(0x46) cnt=1 EVENT=BLIT

<<<seq_e1cz>>>
- **IB1 0x29_00218000 (DX11 IBOS)**: IB->00239000 > SKIP_IB2=1 > EVT:CACHE_INVALIDATE? > EVT:UNK_3F > EVT:PC_CCU_INVALIDATE_DEPTH > EVT:PC_CCU_INVALIDATE_COLOR > EVT:LRZ_FLUSH > IB->00152000 > MARKER:RM6_BINNING > EVT:UNK_2C > IB->0062e010 > IB->00414000 > EVT:UNK_2D > EVT:CACHE_FLUSH_TS@0x29_00000000=0x0 > EVT:UNK_3F > START_BIN > IB->00321000 > IB->00435000 > IB->0062e010 > SKIP_IB2=1 > IB->0060d000 > SKIP_IB2=0 > MARKER:RM6_ENDVIS(0x15) > MARKER:RM6_RESOLVE(0x16) > IB->00342000 > MARKER:RM6_YIELD > END_BIN > EVT:PC_CCU_RESOLVE_TS?@0x29_00000008=0x0 > EVT:UNK_3F > EVT:LRZ_FLUSH > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_00000000=0xdead0000 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_00000000=0xdead0001 > EVT:UNK_3F > SKIP_IB2=0 > EVT:CACHE_FLUSH_TS@0x29_00000000=0xdead0000 > EVT:UNK_3F
- **IB2 0x29_00239000 (DX11 ASYN)**: MARKER:RM6_BYPASS > MARKER:RM6_BLIT2DSCALE > BLIT_OP:SCALE > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_00000008=0xdd > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_00000008=0xde > EVT:UNK_3F > WAIT_MEM_GTE@0x29_00000008>=0xde
- **IB2 0x29_00152000 (DX11 VPRE)**: 
- **IB2 0x29_0062e010 (без тега)**: 
- **IB2 0x29_00414000 (DX11 VBIN)** [частично]: EVT:UNK_3F > DRAW > DRAW > DRAW > DRAW > DRAW
- **IB2 0x29_00321000 (DX11 LOAD)**: EVT:BLIT
- **IB2 0x29_00435000 (DX11 PREA)**: 
- **IB2 0x29_0062e010 (без тега)**: 
- **IB2 0x29_0060d000 (DX11 REND)** [частично]: EVT:UNK_3F > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW > DRAW
- **IB2 0x29_00342000 (DX11 STOR)**: EVT:BLIT

<<<raw_e1cz>>>
- 0x29_00239000 +0x134 -> 0x24_0048c000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_0062e010 +0x10 -> 0x24_0048c000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_00321000 +0xd8 -> 0x24_0048c000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_00342000 +0xd8 -> 0x24_0048c000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff

<<<win_e1cz>>>
- 0x24_0048c000: RB_2D_DST@DX11 ASYN; RB_MRT[0].BASE@0x29_0062e010; RB_BLIT_DST@DX11 LOAD; RB_MRT[0].BASE@0x29_0062e010; RB_BLIT_DST@DX11 STOR

<<<pool_e1cz>>>
- 0x29_0008c528 .. 0x29_0008dfe4 (6844 B, групп: 72)
- 0x29_000a1000 .. 0x29_000a4d20 (15648 B, групп: 235)

<<<pool_n_e1cz>>>
307

<<<read_e1cz>>>
| 0x29_00415000 | 0x7e8c | остаток IB2 0x29_00414000 (DX11 VBIN): слов 1024..9122 из 9123; страницы ВА надо переводить в ФА обходом (дамп был одной страницей [wc]) |
| 0x29_0060e000 | 0x1a84 | остаток IB2 0x29_0060d000 (DX11 REND): слов 1024..2720 из 2721; страницы ВА надо переводить в ФА обходом (дамп был одной страницей [wc]) |
| 0x29_00000000 | 0x1000 | страница меток/fence (EVENT_WRITE PC_CCU_FLUSH_DEPTH_TS?...) |
| 0x29_003ad000 | 0x100 | шейдер/состояние для LOAD_STATE6 INDIRECT (NUM_UNIT=2 DST_OFF=0x0) |
| 0x29_003ae000 | 0x10000 | UBO (LOAD_STATE6 DIRECT UBO[18] SB6_VS_SHADER), размер из дескриптора |
| 0x28_0003b000 | 0x10 | вершинный буфер (VFD_FETCH[0].BASE) SIZE=0x10 B STRIDE=0x4 |
| 0x28_000065e8 | 0x343a4 | вершинный буфер (VFD_FETCH[1].BASE) SIZE=0x343a4 B STRIDE=0x10 |
| 0x29_00384000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[0] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00466000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[1] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_004ff000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[2] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00062000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[3] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_002ecc00 | 0x1000 | bindless-набор SP_BINDLESS_BASE[4] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00f17800 | 0x100 | буфер VSC (VSC_DRAW_STRM_SIZE_ADDRESS) |
| 0x29_00f18000 | 0x100 | буфер VSC (VSC_PRIM_STRM_ADDRESS) |
| 0x29_0071f000 | 0x100 | буфер VSC (VSC_DRAW_STRM_ADDRESS) |
| 0x27_00000000 | 0xc | индексный буфер: MAX_INDICES=6 idx=16bit |
| 0x29_002d7000 | 0x100 | шейдер/состояние для LOAD_STATE6 INDIRECT (NUM_UNIT=1 DST_OFF=0x0) |
| 0x29_002d8000 | 0x10000 | UBO (LOAD_STATE6 DIRECT UBO[18] SB6_VS_SHADER), размер из дескриптора |
| 0x29_00388000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[0] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00468000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[1] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_004ff800 | 0x1000 | bindless-набор SP_BINDLESS_BASE[2] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00062780 | 0x1000 | bindless-набор SP_BINDLESS_BASE[3] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_002ecd80 | 0x1000 | bindless-набор SP_BINDLESS_BASE[4] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x28_00000000 | 0x3a98c | вершинный буфер (VFD_FETCH[0].BASE) SIZE=0x3a98c B STRIDE=0xc |
| 0x29_0038c000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[0] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_0046a000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[1] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00500000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[2] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00062f00 | 0x1000 | bindless-набор SP_BINDLESS_BASE[3] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_002ecf00 | 0x1000 | bindless-набор SP_BINDLESS_BASE[4] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x28_00006a08 | 0x33f84 | вершинный буфер (VFD_FETCH[1].BASE) SIZE=0x33f84 B STRIDE=0x10 |
| 0x29_00390000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[0] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_0046c000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[1] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00500800 | 0x1000 | bindless-набор SP_BINDLESS_BASE[2] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00063680 | 0x1000 | bindless-набор SP_BINDLESS_BASE[3] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_002ed080 | 0x1000 | bindless-набор SP_BINDLESS_BASE[4] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00394000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[0] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_0046e000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[1] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00501000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[2] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_0051c000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[3] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_002ed200 | 0x1000 | bindless-набор SP_BINDLESS_BASE[4] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x28_00006a58 | 0x33f34 | вершинный буфер (VFD_FETCH[1].BASE) SIZE=0x33f34 B STRIDE=0x10 |
| 0x29_000aa000 | 0x80 | префикс CP_START_BIN (PREFIX_DWORDS=0x20) |

<<<ib_e1cy>>>
| # | вид | GPU VA | PA (дамп) | declared dw | снято dw | % снято | тег NOP | пакетов | примечание |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | IB1 | 0x29_0039c000 | 0x9b719000 | 703 | 703 | 100.0 | DX11 IBOS | 272 | плоский дамп L0x300; размер IB1 = 0x2bf dw по кольцу (батч fence 235, PLAN.md), слова 703..767 дампа — остаток прежнего батча, не декодируются |
| 1 | IB2 | 0x29_004c5000 | 0x1b9922000 | 264 | 264 | 100.0 | DX11 ASYN | 74 |  |
| 2 | IB2 | 0x29_0083d000 | 0xb2386000 | 697 | 697 | 100.0 | DX11 VPRE | 125 |  |
| 3 | IB2 | 0x29_005f3000 | 0x940cf000 | 72 | 72 | 100.0 | DX11 LOAD | 30 |  |
| 4 | IB2 | 0x29_01f1d000 | 0x187b32000 | 263 | 263 | 100.0 | DX11 PREA | 82 |  |
| 5 | IB2 | 0x29_0085e000 | 0xca587000 | 135 | 135 | 100.0 | DX11 REND | 6 |  |
| 6 | IB2 | 0x29_00614000 | 0xc91fd000 | 72 | 72 | 100.0 | DX11 STOR | 30 |  |

<<<fam_e1cy>>>
| семейство (регистр/пакет) | записей | уникальных адресов | зоны | R/W | блок [г] | мин..макс адрес | в 0x24-диапазонах E1cz/E1cy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CP_INDIRECT_BUFFER | 21 | 20 | 0x29 | R | CP(IB fetch) | 0x29_00407504 .. 0x29_01f1e040 | floor64K в снятом: 0 |
| RB_2D_DST | 3 | 3 | 0x24 | W | RB/CCU | 0x24_023f4000 .. 0x24_04976000 | floor64K в снятом: 1 |
| EVENT_WRITE PC_CCU_FLUSH_DEPTH_TS? | 8 | 2 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_002ad000 .. 0x29_002ad008 | floor64K в снятом: 0 |
| EVENT_WRITE PC_CCU_FLUSH_COLOR_TS? | 8 | 2 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_002ad000 .. 0x29_002ad008 | floor64K в снятом: 0 |
| CP_WAIT_MEM_GTE POLL_ADDR | 3 | 1 | 0x29 | R | CP(poll) | 0x29_002ad008 | floor64K в снятом: 0 |
| SP_VS_OBJ_START | 1 | 1 | 0x29 | R | SP | 0x29_00657000 | floor64K в снятом: 0 |
| LOAD_STATE6 INDIRECT ST6_SHADER SB6_VS_SHADER | 1 | 1 | 0x29 | R | CP/HLSQ(state load) | 0x29_00657000 | floor64K в снятом: 0 |
| VFD_FETCH[i].BASE | 1 | 1 | 0x28 | R | VFD | 0x28_0007a000 | floor64K в снятом: 0 |
| SP_BINDLESS_BASE[i].ADDR | 5 | 5 | 0x29 | R | SP | 0x29_00308400 .. 0x29_01bbe000 | floor64K в снятом: 0 |
| HLSQ_BINDLESS_BASE[i].ADDR | 5 | 5 | 0x29 | R | SP/HLSQ | 0x29_00308400 .. 0x29_01bbe000 | floor64K в снятом: 0 |
| VSC_DRAW_STRM_SIZE_ADDRESS | 1 | 1 | 0x29 | W | VSC/CP | 0x29_0281a800 | floor64K в снятом: 0 |
| VSC_PRIM_STRM_ADDRESS | 1 | 1 | 0x29 | W | VSC/CP | 0x29_0281b000 | floor64K в снятом: 0 |
| VSC_DRAW_STRM_ADDRESS | 1 | 1 | 0x29 | W | VSC/CP | 0x29_02022000 | floor64K в снятом: 0 |
| EVENT_WRITE CACHE_FLUSH_TS | 6 | 1 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_002ad000 | floor64K в снятом: 0 |
| CP_START_BIN PREFIX_ADDR | 1 | 1 | 0x29 | R | CP(prefix IB fetch) | 0x29_00357000 | floor64K в снятом: 0 |
| RB_BLIT_FLAG_DST | 2 | 1 | 0x24 | W | RB/CCU | 0x24_0497c000 | floor64K в снятом: 1 |
| RB_BLIT_DST | 2 | 1 | 0x24 | W | RB/CCU | 0x24_0497e000 | floor64K в снятом: 1 |
| SET_DRAW_STATE group N | 62 | 46 | 0x29 | R | CP(state IB fetch) | 0x29_00350498 .. 0x29_00351680 | floor64K в снятом: 0 |
| DRAW_INDX_OFFSET INDX_BASE (SRC=DMA) | 2 | 1 | 0x27 | R | PC/VFD(index fetch) | 0x27_00000000 | floor64K в снятом: 0 |
| EVENT_WRITE PC_CCU_RESOLVE_TS? | 1 | 1 | 0x29 | W | RB/CCU/CP(ts write) | 0x29_002ad008 | floor64K в снятом: 0 |

<<<blit_e1cy>>>
**2D-блит #1: e1cy IB2 0x29_004c5000 +0x174 (пакет CP_BLIT, op=3 SCALE)**

- RB_2D_BLIT_CNTL=0x05f00580: ROTATE=ROTATE_0 SOLID_COLOR COLOR_FORMAT=FMT6_8_UINT MASK=0xf IFMT=R2D_INT8
- RB_2D_DST_INFO=0x5: формат=FMT6_8_UINT, тайлинг=TILE6_LINEAR, FLAGS(UBWC)=0, SRGB=0
- RB_2D_DST=0x24_03381000 (кратность 64 КиБ: НЕТ; addr&0xFFFF=0x1000); PITCH=64 B (raw 0x1 << 6)
- прямоугольник назначения GRAS_2D_DST_TL/BR (BR включительно): X 0..63, Y 0..63 = 64x64 px; bpp=1
- [Ф по формуле] линейный: затрагивает [0x24_03381000, 0x24_03382000) (4096 B, 1 стр.)
- строки RMW: границы по строке в пределах pitch; все адреса >= RB_2D_DST (смещения неотрицательны)
- FLAGS: RB_2D_DST_FLAGS(0x8c20..) в пакетах НЕ записывается (блок 0x8c17 cnt=9 покрывает 0x8c17..0x8c1f); FLAGS-бит INFO=0; плоскости PLANE1/2=0x00_00000000/0x00_00000000 (нулевые)
- источник: SOLID_COLOR=1 -> источник НЕ читается (заливка цветом C0..C3=0x0,0x0,0x0,0x0); SP_PS_2D_SRC_INFO=0x0, SP_PS_2D_SRC=0x00_00000000, SIZE=0x0, PITCH raw 0x0, SP_PS_2D_SRC_FLAGS=0x00_00000000; SRC_TL/BR X/Y=[0, 0, 0, 0]
- SP_2D_DST_FORMAT(0xacc0)=0x0000f02d
- окно CCU 64 КиБ: [0x24_03380000, 0x24_03390000); страниц до RB_2D_DST внутри окна: 1; FAR 0x24_04970000; floor64K(RB_2D_DST)==FAR: нет; floor64K в диапазоне проверки [0x24_04900000..0x24_04975fff]: нет

**2D-блит #2: e1cy IB2 0x29_004c5000 +0x2a4 (пакет CP_BLIT, op=3 SCALE)**

- RB_2D_BLIT_CNTL=0x05f00580: ROTATE=ROTATE_0 SOLID_COLOR COLOR_FORMAT=FMT6_8_UINT MASK=0xf IFMT=R2D_INT8
- RB_2D_DST_INFO=0x5: формат=FMT6_8_UINT, тайлинг=TILE6_LINEAR, FLAGS(UBWC)=0, SRGB=0
- RB_2D_DST=0x24_04976000 (кратность 64 КиБ: НЕТ; addr&0xFFFF=0x6000); PITCH=64 B (raw 0x1 << 6)
- прямоугольник назначения GRAS_2D_DST_TL/BR (BR включительно): X 0..63, Y 0..63 = 64x64 px; bpp=1
- [Ф по формуле] линейный: затрагивает [0x24_04976000, 0x24_04977000) (4096 B, 1 стр.)
- строки RMW: границы по строке в пределах pitch; все адреса >= RB_2D_DST (смещения неотрицательны)
- FLAGS: RB_2D_DST_FLAGS(0x8c20..) в пакетах НЕ записывается (блок 0x8c17 cnt=9 покрывает 0x8c17..0x8c1f); FLAGS-бит INFO=0; плоскости PLANE1/2=0x00_00000000/0x00_00000000 (нулевые)
- источник: SOLID_COLOR=1 -> источник НЕ читается (заливка цветом C0..C3=0x0,0x0,0x0,0x0); SP_PS_2D_SRC_INFO=0x0, SP_PS_2D_SRC=0x00_00000000, SIZE=0x0, PITCH raw 0x0, SP_PS_2D_SRC_FLAGS=0x00_00000000; SRC_TL/BR X/Y=[0, 0, 0, 0]
- SP_2D_DST_FORMAT(0xacc0)=0x0000f02d
- окно CCU 64 КиБ: [0x24_04970000, 0x24_04980000); страниц до RB_2D_DST внутри окна: 6; FAR 0x24_04970000; floor64K(RB_2D_DST)==FAR: ДА; floor64K в диапазоне проверки [0x24_04900000..0x24_04975fff]: ДА

**2D-блит #3: e1cy IB2 0x29_004c5000 +0x3d4 (пакет CP_BLIT, op=3 SCALE)**

- RB_2D_BLIT_CNTL=0x05f00580: ROTATE=ROTATE_0 SOLID_COLOR COLOR_FORMAT=FMT6_8_UINT MASK=0xf IFMT=R2D_INT8
- RB_2D_DST_INFO=0x5: формат=FMT6_8_UINT, тайлинг=TILE6_LINEAR, FLAGS(UBWC)=0, SRGB=0
- RB_2D_DST=0x24_023f4000 (кратность 64 КиБ: НЕТ; addr&0xFFFF=0x4000); PITCH=64 B (raw 0x1 << 6)
- прямоугольник назначения GRAS_2D_DST_TL/BR (BR включительно): X 0..63, Y 0..63 = 64x64 px; bpp=1
- [Ф по формуле] линейный: затрагивает [0x24_023f4000, 0x24_023f5000) (4096 B, 1 стр.)
- строки RMW: границы по строке в пределах pitch; все адреса >= RB_2D_DST (смещения неотрицательны)
- FLAGS: RB_2D_DST_FLAGS(0x8c20..) в пакетах НЕ записывается (блок 0x8c17 cnt=9 покрывает 0x8c17..0x8c1f); FLAGS-бит INFO=0; плоскости PLANE1/2=0x00_00000000/0x00_00000000 (нулевые)
- источник: SOLID_COLOR=1 -> источник НЕ читается (заливка цветом C0..C3=0x0,0x0,0x0,0x0); SP_PS_2D_SRC_INFO=0x0, SP_PS_2D_SRC=0x00_00000000, SIZE=0x0, PITCH raw 0x0, SP_PS_2D_SRC_FLAGS=0x00_00000000; SRC_TL/BR X/Y=[0, 0, 0, 0]
- SP_2D_DST_FORMAT(0xacc0)=0x0000f02d
- окно CCU 64 КиБ: [0x24_023f0000, 0x24_02400000); страниц до RB_2D_DST внутри окна: 4; FAR 0x24_04970000; floor64K(RB_2D_DST)==FAR: нет; floor64K в диапазоне проверки [0x24_04900000..0x24_04975fff]: нет


<<<rblit_e1cy>>>
| IB (тег) | пакет | RB_BLIT_INFO | DST_INFO (формат/тайл/FLAGS) | RB_BLIT_DST | PITCH B | FLAG_DST | SCISSOR TL..BR | охват по строкам [г] | addr&0xFFFF | floor64K | флаги проверки |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0x29_005f3000 DX11 LOAD | +0x118 CP_EVENT_WRITE BLIT | 0x203 [UNK0 GMEM UNK8=0x2] | 0x1807 [TILE_MODE=TILE6_3 FLAGS COLOR_FORMAT=FMT6_8_8_8_8_UNORM] | 0x24_0497e000 | 3072 | 0x24_0497c000 | (0,0)..(767,447) | [0x24_0497e000, 0x24_04ace000) | 0xe000 | 0x24_04970000 | FLOOR64K_IN_FREED,WIN64K_OVERLAPS_FREED,FLOOR64K==FAR |
| 0x29_00614000 DX11 STOR | +0x118 CP_EVENT_WRITE BLIT | 0x200 [UNK8=0x2] | 0x1807 [TILE_MODE=TILE6_3 FLAGS COLOR_FORMAT=FMT6_8_8_8_8_UNORM] | 0x24_0497e000 | 3072 | 0x24_0497c000 | (0,0)..(767,447) | [0x24_0497e000, 0x24_04ace000) | 0xe000 | 0x24_04970000 | FLOOR64K_IN_FREED,WIN64K_OVERLAPS_FREED,FLOOR64K==FAR |

<<<tails_e1cy>>>
- **IB1 0x29_0039c000 (DX11 IBOS)**:
  - +0xac0 CP_EVENT_WRITE(0x46) cnt=4 EVENT=PC_CCU_FLUSH_COLOR_TS? ADDR=0x29_002ad000
  - +0xad4 CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
  - +0xadc CP_WAIT_FOR_IDLE(0x26) cnt=0
  - +0xae0 CP_EVENT_WRITE(0x46) cnt=4 EVENT=CACHE_FLUSH_TS ADDR=0x29_002ad000
  - +0xaf4 CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
- **IB2 0x29_004c5000 (DX11 ASYN)**:
  - +0x3d4 CP_BLIT(0x2c) cnt=1
  - +0x3dc CP_EVENT_WRITE(0x46) cnt=4 EVENT=PC_CCU_FLUSH_DEPTH_TS? ADDR=0x29_002ad008
  - +0x3f0 CP_EVENT_WRITE(0x46) cnt=4 EVENT=PC_CCU_FLUSH_COLOR_TS? ADDR=0x29_002ad008
  - +0x404 CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
  - +0x40c CP_UNK_A6XX_14(0x14) cnt=4
- **IB2 0x29_0083d000 (DX11 VPRE)**:
  - +0xab4 PKT4 reg 0x8100 GRAS_LRZ_CNTL cnt=1
  - +0xabc PKT4 reg 0xa00e VFD_INDEX_OFFSET cnt=1
  - +0xac4 PKT4 reg 0xa00f VFD_INSTANCE_START_OFFSET cnt=1
  - +0xacc CP_UNKNOWN_1A(0x1a) cnt=1
  - +0xad4 CP_SET_DRAW_STATE(0x43) cnt=3
- **IB2 0x29_005f3000 (DX11 LOAD)**:
  - +0x0e0 PKT4 reg 0x88d7 RB_BLIT_DST_INFO cnt=5
  - +0x0f8 PKT4 reg 0x88d5 RB_MSAA_CNTL cnt=2
  - +0x104 PKT4 reg 0x88d0 RB_UNKNOWN_88D0 cnt=1
  - +0x10c PKT4 reg 0x88d1 RB_BLIT_SCISSOR_TL cnt=2
  - +0x118 CP_EVENT_WRITE(0x46) cnt=1 EVENT=BLIT
- **IB2 0x29_01f1d000 (DX11 PREA)**:
  - +0x2c4 CP_UNKNOWN_1A(0x1a) cnt=1
  - +0x2cc CP_SET_DRAW_STATE(0x43) cnt=3
  - +0x2dc CP_SET_MODE(0x63) cnt=1
  - +0x2e4 CP_SET_DRAW_STATE(0x43) cnt=75
  - +0x414 CP_SET_MODE(0x63) cnt=1
- **IB2 0x29_0085e000 (DX11 REND)**:
  - +0x010 CP_SET_DRAW_STATE(0x43) cnt=63
  - +0x110 CP_EVENT_WRITE(0x46) cnt=1 EVENT=UNK_3F
  - +0x118 CP_DRAW_INDX_OFFSET(0x38) cnt=7 DRAW
  - +0x138 CP_SET_DRAW_STATE(0x43) cnt=48
  - +0x1fc CP_DRAW_INDX_OFFSET(0x38) cnt=7 DRAW
- **IB2 0x29_00614000 (DX11 STOR)**:
  - +0x0e0 PKT4 reg 0x88d7 RB_BLIT_DST_INFO cnt=5
  - +0x0f8 PKT4 reg 0x88d5 RB_MSAA_CNTL cnt=2
  - +0x104 PKT4 reg 0x88d0 RB_UNKNOWN_88D0 cnt=1
  - +0x10c PKT4 reg 0x88d1 RB_BLIT_SCISSOR_TL cnt=2
  - +0x118 CP_EVENT_WRITE(0x46) cnt=1 EVENT=BLIT

<<<seq_e1cy>>>
- **IB1 0x29_0039c000 (DX11 IBOS)**: IB->004c5000 > SKIP_IB2=1 > EVT:CACHE_INVALIDATE? > EVT:UNK_3F > EVT:PC_CCU_INVALIDATE_DEPTH > EVT:PC_CCU_INVALIDATE_COLOR > EVT:LRZ_FLUSH > IB->0083d000 > MARKER:RM6_BINNING > EVT:UNK_2C > IB->006de010 > IB->00407504 > EVT:UNK_2D > EVT:CACHE_FLUSH_TS@0x29_002ad000=0x0 > EVT:UNK_3F > START_BIN > IB->005f3000 > IB->01f1d000 > IB->006de010 > SKIP_IB2=1 > IB->0085e000 > SKIP_IB2=0 > MARKER:RM6_ENDVIS(0x15) > MARKER:RM6_RESOLVE(0x16) > IB->00614000 > MARKER:RM6_YIELD > END_BIN > EVT:PC_CCU_RESOLVE_TS?@0x29_002ad008=0x0 > EVT:UNK_3F > EVT:LRZ_FLUSH > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad000=0xdead0000 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad000=0xdead0001 > EVT:UNK_3F > SKIP_IB2=0 > EVT:CACHE_FLUSH_TS@0x29_002ad000=0xdead0000 > EVT:UNK_3F > SKIP_IB2=0 > EVT:CACHE_INVALIDATE? > EVT:UNK_3F > EVT:PC_CCU_INVALIDATE_DEPTH > EVT:PC_CCU_INVALIDATE_COLOR > EVT:LRZ_FLUSH > MARKER:RM6_BYPASS > IB->01f1d41c > IB->006de20c > SKIP_IB2=1 > IB->0085e21c > SKIP_IB2=0 > EVT:LRZ_FLUSH > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad000=0xdead0000 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad000=0xdead0001 > EVT:UNK_3F > EVT:CACHE_FLUSH_TS@0x29_002ad000=0xdead0000 > EVT:UNK_3F > SKIP_IB2=0 > EVT:CACHE_INVALIDATE? > EVT:UNK_3F > EVT:PC_CCU_INVALIDATE_DEPTH > EVT:PC_CCU_INVALIDATE_COLOR > EVT:LRZ_FLUSH > MARKER:RM6_BYPASS > IB->01f1d828 > IB->006de408 > SKIP_IB2=1 > IB->0085e434 > SKIP_IB2=0 > EVT:LRZ_FLUSH > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad000=0xdead0000 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad000=0xdead0001 > EVT:UNK_3F > EVT:CACHE_FLUSH_TS@0x29_002ad000=0xdead0000 > EVT:UNK_3F > SKIP_IB2=0 > EVT:CACHE_INVALIDATE? > EVT:UNK_3F > EVT:PC_CCU_INVALIDATE_DEPTH > EVT:PC_CCU_INVALIDATE_COLOR > EVT:LRZ_FLUSH > MARKER:RM6_BYPASS > IB->01f1dc34 > IB->006de604 > SKIP_IB2=1 > IB->0085e568 > SKIP_IB2=0 > EVT:LRZ_FLUSH > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad000=0xdead0000 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad000=0xdead0001 > EVT:UNK_3F > EVT:CACHE_FLUSH_TS@0x29_002ad000=0xdead0000 > EVT:UNK_3F > SKIP_IB2=0 > EVT:CACHE_INVALIDATE? > EVT:UNK_3F > EVT:PC_CCU_INVALIDATE_DEPTH > EVT:PC_CCU_INVALIDATE_COLOR > EVT:LRZ_FLUSH > MARKER:RM6_BYPASS > IB->01f1e040 > IB->006de800 > SKIP_IB2=1 > IB->0085e69c > SKIP_IB2=0 > EVT:LRZ_FLUSH > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad000=0xdead0000 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad000=0xdead0001 > EVT:UNK_3F > EVT:CACHE_FLUSH_TS@0x29_002ad000=0xdead0000 > EVT:UNK_3F
- **IB2 0x29_004c5000 (DX11 ASYN)**: MARKER:RM6_BYPASS > MARKER:RM6_BLIT2DSCALE > BLIT_OP:SCALE > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad008=0x1e1 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad008=0x1e2 > EVT:UNK_3F > WAIT_MEM_GTE@0x29_002ad008>=0x1e2 > MARKER:RM6_BYPASS > MARKER:RM6_BLIT2DSCALE > BLIT_OP:SCALE > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad008=0x1e3 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad008=0x1e4 > EVT:UNK_3F > WAIT_MEM_GTE@0x29_002ad008>=0x1e4 > MARKER:RM6_BYPASS > MARKER:RM6_BLIT2DSCALE > BLIT_OP:SCALE > EVT:PC_CCU_FLUSH_DEPTH_TS?@0x29_002ad008=0x1e5 > EVT:PC_CCU_FLUSH_COLOR_TS?@0x29_002ad008=0x1e6 > EVT:UNK_3F > WAIT_MEM_GTE@0x29_002ad008>=0x1e6
- **IB2 0x29_0083d000 (DX11 VPRE)**: 
- **IB2 0x29_005f3000 (DX11 LOAD)**: EVT:BLIT
- **IB2 0x29_01f1d000 (DX11 PREA)**: 
- **IB2 0x29_0085e000 (DX11 REND)**: EVT:UNK_3F > DRAW > DRAW
- **IB2 0x29_00614000 (DX11 STOR)**: EVT:BLIT

<<<raw_e1cy>>>
- 0x29_004c5000 +0x264 -> 0x24_04976000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_005f3000 +0xd4 -> 0x24_0497c000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_005f3000 +0xe8 -> 0x24_0497e000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_00614000 +0xd4 -> 0x24_0497c000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff
- 0x29_00614000 +0xe8 -> 0x24_0497e000 [в диапазоне: нет; floor64K в диапазоне: ДА] маски: mask=ffffffff/ffffffff mask=ffffffff/1ffff

<<<win_e1cy>>>
- 0x24_04976000: RB_2D_DST@DX11 ASYN
- 0x24_0497c000: RB_BLIT_FLAG_DST@DX11 LOAD; RB_BLIT_FLAG_DST@DX11 STOR
- 0x24_0497e000: RB_BLIT_DST@DX11 LOAD; RB_BLIT_DST@DX11 STOR

<<<pool_e1cy>>>
- 0x29_00350498 .. 0x29_00351688 (4592 B, групп: 62)

<<<pool_n_e1cy>>>
62

<<<read_e1cy>>>
| 0x29_006de010 | 0x1fc | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x1d8, но НЕ СНЯТ (size=127 dw) |
| 0x29_00407504 | 0x758 | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x1e8, но НЕ СНЯТ (size=470 dw) |
| 0x29_01f1d41c | 0x40c | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x4d4, но НЕ СНЯТ (size=259 dw) |
| 0x29_006de20c | 0x1fc | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x4fc, но НЕ СНЯТ (size=127 dw) |
| 0x29_0085e21c | 0x218 | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x53c, но НЕ СНЯТ (size=134 dw) |
| 0x29_01f1d828 | 0x40c | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x694, но НЕ СНЯТ (size=259 dw) |
| 0x29_006de408 | 0x1fc | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x6bc, но НЕ СНЯТ (size=127 dw) |
| 0x29_0085e434 | 0x134 | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x6fc, но НЕ СНЯТ (size=77 dw) |
| 0x29_01f1dc34 | 0x40c | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x854, но НЕ СНЯТ (size=259 dw) |
| 0x29_006de604 | 0x1fc | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x87c, но НЕ СНЯТ (size=127 dw) |
| 0x29_0085e568 | 0x134 | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0x8bc, но НЕ СНЯТ (size=77 dw) |
| 0x29_01f1e040 | 0x40c | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0xa14, но НЕ СНЯТ (size=259 dw) |
| 0x29_006de800 | 0x1fc | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0xa3c, но НЕ СНЯТ (size=127 dw) |
| 0x29_0085e69c | 0x134 | IB2 вызван из 0x29_0039c000 (DX11 IBOS) +0xa7c, но НЕ СНЯТ (size=77 dw) |
| 0x29_002ad000 | 0x1000 | страница меток/fence (EVENT_WRITE PC_CCU_FLUSH_DEPTH_TS?...) |
| 0x29_00657000 | 0x100 | шейдер/состояние для LOAD_STATE6 INDIRECT (NUM_UNIT=1 DST_OFF=0x0) |
| 0x28_0007a000 | 0x27100 | вершинный буфер (VFD_FETCH[0].BASE) SIZE=0x27100 B STRIDE=0x20 |
| 0x29_01b59000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[0] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_01b8d000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[1] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_01bbe000 | 0x1000 | bindless-набор SP_BINDLESS_BASE[2] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_01b79300 | 0x1000 | bindless-набор SP_BINDLESS_BASE[3] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_00308400 | 0x1000 | bindless-набор SP_BINDLESS_BASE[4] (64-Б дескрипторы: базы текстур/IBO внутри) |
| 0x29_0281a800 | 0x100 | буфер VSC (VSC_DRAW_STRM_SIZE_ADDRESS) |
| 0x29_0281b000 | 0x100 | буфер VSC (VSC_PRIM_STRM_ADDRESS) |
| 0x29_02022000 | 0x100 | буфер VSC (VSC_DRAW_STRM_ADDRESS) |
| 0x29_00357000 | 0x80 | префикс CP_START_BIN (PREFIX_DWORDS=0x20) |
| 0x27_00000000 | 0x3e80 | индексный буфер: MAX_INDICES=8000 idx=16bit |

<<<z24>>>
| эп. | адрес | регистр/пакет | IB (тег)+смещение | addr&0xFFFF | страниц до адреса в окне 64К | floor64K | в снятом диапазоне / floor64K / ==FAR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| e1cz | 0x24_0048c000 | RB_2D_DST | 0x29_00239000 DX11 ASYN +0x134 | 0xc000 | 12 | 0x24_00480000 | нет / ДА / ДА |
| e1cz | 0x24_0048c000 | RB_MRT[0].BASE | 0x29_0062e010  +0x10 | 0xc000 | 12 | 0x24_00480000 | нет / ДА / ДА |
| e1cz | 0x24_0048c000 | RB_BLIT_DST | 0x29_00321000 DX11 LOAD +0xd8 | 0xc000 | 12 | 0x24_00480000 | нет / ДА / ДА |
| e1cz | 0x24_0048c000 | RB_MRT[0].BASE | 0x29_0062e010  +0x10 | 0xc000 | 12 | 0x24_00480000 | нет / ДА / ДА |
| e1cz | 0x24_0048c000 | RB_BLIT_DST | 0x29_00342000 DX11 STOR +0xd8 | 0xc000 | 12 | 0x24_00480000 | нет / ДА / ДА |
| e1cy | 0x24_03381000 | RB_2D_DST | 0x29_004c5000 DX11 ASYN +0x134 | 0x1000 | 1 | 0x24_03380000 | нет / нет / нет |
| e1cy | 0x24_04976000 | RB_2D_DST | 0x29_004c5000 DX11 ASYN +0x264 | 0x6000 | 6 | 0x24_04970000 | нет / ДА / ДА |
| e1cy | 0x24_023f4000 | RB_2D_DST | 0x29_004c5000 DX11 ASYN +0x394 | 0x4000 | 4 | 0x24_023f0000 | нет / нет / нет |
| e1cy | 0x24_0497c000 | RB_BLIT_FLAG_DST | 0x29_005f3000 DX11 LOAD +0xd4 | 0xc000 | 12 | 0x24_04970000 | нет / ДА / ДА |
| e1cy | 0x24_0497e000 | RB_BLIT_DST | 0x29_005f3000 DX11 LOAD +0xe8 | 0xe000 | 14 | 0x24_04970000 | нет / ДА / ДА |
| e1cy | 0x24_0497c000 | RB_BLIT_FLAG_DST | 0x29_00614000 DX11 STOR +0xd4 | 0xc000 | 12 | 0x24_04970000 | нет / ДА / ДА |
| e1cy | 0x24_0497e000 | RB_BLIT_DST | 0x29_00614000 DX11 STOR +0xe8 | 0xe000 | 14 | 0x24_04970000 | нет / ДА / ДА |

<<<align>>>
| регистр (offset) | тип в xml | align (байт) | нижних бит игнорируется | игнорирует 16 бит? | shr/low-поля | записан в IB (E1cz / E1cy) | значения: addr&0xFFFF |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0x8c18 RB_2D_DST | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x24_0048c000(0xc000); e1cy: 0x24_023f4000(0x4000), 0x24_03381000(0x1000), 0x24_04976000(0x6000) | 0xc000; 0x1000; 0x6000; 0x4000 |
| 0x8c1b RB_2D_DST_PLANE1 | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x00_00000000(0x0000); e1cy: 0x00_00000000(0x0000) | - |
| 0x8c1e RB_2D_DST_PLANE2 | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x00_00000000(0x0000); e1cy: 0x00_00000000(0x0000) | - |
| 0x8c20 RB_2D_DST_FLAGS | waddress | 64 | 6 (<= 64 B) | нет | - | не записывался | - |
| 0x8c23 RB_2D_DST_FLAGS_PLANE | waddress | 64 | 6 (<= 64 B) | нет | - | не записывался | - |
| 0x88d8 RB_BLIT_DST | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x24_0048c000(0xc000); e1cy: 0x24_0497e000(0xe000) | 0xc000; 0xc000; 0xe000; 0xe000 |
| 0x88dc RB_BLIT_FLAG_DST | waddress | 64 | 6 (<= 64 B) | нет | - | e1cy: 0x24_0497c000(0xc000) | 0xc000; 0xc000 |
| 0x8825 RB_MRT[0].BASE | waddress | 1 | 0 (<= 1 B) | нет | - | e1cz: 0x24_0048c000(0xc000) | 0xc000; 0xc000 |
| 0x8903 RB_MRT_FLAG_BUFFER[0].ADDR | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x00_00000000(0x0000) | - |
| 0x8875 RB_DEPTH_BUFFER_BASE | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x00_00000000(0x0000) | - |
| 0x8884 RB_STENCIL_BUFFER_BASE | waddress | 64 | 6 (<= 64 B) | нет | - | не записывался | - |
| 0x8900 RB_DEPTH_FLAG_BUFFER_BASE | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x00_00000000(0x0000) | - |
| 0x88f1 RB_UNK_FLAG_BUFFER_BASE | waddress | 64 | 6 (<= 64 B) | нет | - | не записывался | - |
| 0x8927 RB_SAMPLE_COUNT_ADDR | waddress | 16 | 4 (<= 16 B) | нет | - | не записывался | - |
| 0x8e51 RB_UNKNOWN_8E51 | waddress | 1 | 0 (<= 1 B) | нет | - | не записывался | - |
| 0x8103 GRAS_LRZ_BUFFER_BASE | waddress | 256 | 8 (<= 256 B) | нет | - | e1cz: 0x00_00000000(0x0000) | - |
| 0x8106 GRAS_LRZ_FAST_CLEAR_BUFFER_BASE | waddress | 64 | 6 (<= 64 B) | нет | - | e1cz: 0x00_00000000(0x0000) | - |
| 0xb4c2 SP_PS_2D_SRC | address | 16 | 4 (<= 16 B) | нет | - | e1cz: 0x00_00000000(0x0000); e1cy: 0x00_00000000(0x0000) | - |
| 0xb4ca SP_PS_2D_SRC_FLAGS | address | 16 | 4 (<= 16 B) | нет | - | e1cz: 0x00_00000000(0x0000); e1cy: 0x00_00000000(0x0000) | - |

<<<rbinv>>>
| offset | регистр | тип/align в xml | E1cz: значения (x кол-во) | E1cy: значения (x кол-во) |
| --- | --- | --- | --- | --- |
| 0x8800 | RB_BIN_CONTROL | - | 0x200361c x7; 0x4361c x1; 0x3c0361c x1; 0x361c x1 | 0x3c00000 x16; 0x2001c0c x5; 0x41c0c x1; 0x3c01c0c x1; ...(+1) |
| 0x8801 | RB_RENDER_CNTL | - | 0x90 x5 | 0x10090 x1 |
| 0x8802 | RB_RAS_MSAA_CNTL | - | 0x0 x1 | 0x0 x1 |
| 0x8803 | RB_DEST_MSAA_CNTL | - | 0x0 x5 | 0x0 x1 |
| 0x8804 | RB_SAMPLE_CONFIG | a6xx_sample_config | 0x0 x2 | 0x0 x2 |
| 0x8805 | RB_SAMPLE_LOCATION_0 | a6xx_sample_locations | 0x0 x2 | 0x0 x2 |
| 0x8806 | RB_SAMPLE_LOCATION_1 | a6xx_sample_locations | 0x0 x2 | 0x0 x2 |
| 0x880f | RB_SRGB_CNTL | - | 0x0 x1 | 0x0 x1 |
| 0x8811 | RB_UNKNOWN_8811 | - | 0x40 x2 | 0x40 x2 |
| 0x8818 | RB_UNKNOWN_8818 | - | 0x0 x2 | 0x0 x2 |
| 0x8822 | RB_MRT[0].BUF_INFO | - | 0x202 x2 | - |
| 0x8823 | RB_MRT[0].PITCH | uint | 0x1c x2 | - |
| 0x8824 | RB_MRT[0].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x8825 | RB_MRT[0].BASE | waddress align=1 | 0x24_0048c000 x2 | - |
| 0x8827 | RB_MRT[0].BASE_GMEM | - | 0x0 x2 | - |
| 0x882a | RB_MRT[1].BUF_INFO | - | 0x0 x2 | - |
| 0x882b | RB_MRT[1].PITCH | uint | 0x0 x2 | - |
| 0x882c | RB_MRT[1].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x882d | RB_MRT[1].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x882f | RB_MRT[1].BASE_GMEM | - | 0x0 x2 | - |
| 0x8832 | RB_MRT[2].BUF_INFO | - | 0x0 x2 | - |
| 0x8833 | RB_MRT[2].PITCH | uint | 0x0 x2 | - |
| 0x8834 | RB_MRT[2].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x8835 | RB_MRT[2].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x8837 | RB_MRT[2].BASE_GMEM | - | 0x0 x2 | - |
| 0x883a | RB_MRT[3].BUF_INFO | - | 0x0 x2 | - |
| 0x883b | RB_MRT[3].PITCH | uint | 0x0 x2 | - |
| 0x883c | RB_MRT[3].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x883d | RB_MRT[3].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x883f | RB_MRT[3].BASE_GMEM | - | 0x0 x2 | - |
| 0x8842 | RB_MRT[4].BUF_INFO | - | 0x0 x2 | - |
| 0x8843 | RB_MRT[4].PITCH | uint | 0x0 x2 | - |
| 0x8844 | RB_MRT[4].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x8845 | RB_MRT[4].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x8847 | RB_MRT[4].BASE_GMEM | - | 0x0 x2 | - |
| 0x884a | RB_MRT[5].BUF_INFO | - | 0x0 x2 | - |
| 0x884b | RB_MRT[5].PITCH | uint | 0x0 x2 | - |
| 0x884c | RB_MRT[5].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x884d | RB_MRT[5].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x884f | RB_MRT[5].BASE_GMEM | - | 0x0 x2 | - |
| 0x8852 | RB_MRT[6].BUF_INFO | - | 0x0 x2 | - |
| 0x8853 | RB_MRT[6].PITCH | uint | 0x0 x2 | - |
| 0x8854 | RB_MRT[6].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x8855 | RB_MRT[6].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x8857 | RB_MRT[6].BASE_GMEM | - | 0x0 x2 | - |
| 0x885a | RB_MRT[7].BUF_INFO | - | 0x0 x2 | - |
| 0x885b | RB_MRT[7].PITCH | uint | 0x0 x2 | - |
| 0x885c | RB_MRT[7].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x885d | RB_MRT[7].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x885f | RB_MRT[7].BASE_GMEM | - | 0x0 x2 | - |
| 0x8870 | RB_DEPTH_PLANE_CNTL | - | 0x0 x7 | 0x0 x3 |
| 0x8872 | RB_DEPTH_BUFFER_INFO | - | 0x0 x2 | - |
| 0x8873 | RB_DEPTH_BUFFER_PITCH | uint | 0x0 x2 | - |
| 0x8874 | RB_DEPTH_BUFFER_ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x8875 | RB_DEPTH_BUFFER_BASE | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8877 | RB_DEPTH_BUFFER_BASE_GMEM | - | 0x0 x2 | - |
| 0x8878 | RB_Z_BOUNDS_MIN | float | 0x0 x2 | 0x0 x2 |
| 0x8879 | RB_Z_BOUNDS_MAX | float | 0x0 x2 | 0x0 x2 |
| 0x8881 | RB_STENCIL_INFO | - | 0x0 x2 | - |
| 0x8890 | RB_WINDOW_OFFSET | a6xx_reg_xy | 0x0 x1 | 0x0 x1 |
| 0x8891 | RB_SAMPLE_COUNT_CONTROL | - | 0x2 x2 | 0x2 x2 |
| 0x88c0 | RB_Z_CLAMP_MIN | float | 0x0 x1 | 0x0 x1 |
| 0x88c1 | RB_Z_CLAMP_MAX | float | 0x3f800000 x1 | 0x3f800000 x1 |
| 0x88d0 | RB_UNKNOWN_88D0 | - | 0x0 x2 | 0x0 x2 |
| 0x88d1 | RB_BLIT_SCISSOR_TL | a6xx_reg_xy | 0x0 x2 | 0x0 x2 |
| 0x88d2 | RB_BLIT_SCISSOR_BR | a6xx_reg_xy | 0x65f06bf x2 | 0x1bf02ff x2 |
| 0x88d3 | RB_BIN_CONTROL2 | - | 0x361c x1 | 0x1c0c x1 |
| 0x88d5 | RB_MSAA_CNTL | - | 0x0 x2 | 0x0 x2 |
| 0x88d6 | RB_BLIT_BASE_GMEM | - | 0x0 x2 | 0x0 x2 |
| 0x88d7 | RB_BLIT_DST_INFO | - | 0x103 x2 | 0x1807 x2 |
| 0x88d8 | RB_BLIT_DST | waddress align=64 | 0x24_0048c000 x2 | 0x24_0497e000 x2 |
| 0x88da | RB_BLIT_DST_PITCH | uint | 0x1c x2 | 0x30 x2 |
| 0x88db | RB_BLIT_DST_ARRAY_PITCH | uint | 0x0 x2 | 0x0 x2 |
| 0x88dc | RB_BLIT_FLAG_DST | waddress align=64 | - | 0x24_0497c000 x2 |
| 0x88de | RB_BLIT_FLAG_DST_PITCH | - | - | 0x1 x2 |
| 0x88e3 | RB_BLIT_INFO | - | 0x203 x1; 0x200 x1 | 0x203 x1; 0x200 x1 |
| 0x8900 | RB_DEPTH_FLAG_BUFFER_BASE | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8902 | RB_DEPTH_FLAG_BUFFER_PITCH | - | 0x0 x2 | - |
| 0x8903 | RB_MRT_FLAG_BUFFER[0].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8905 | RB_MRT_FLAG_BUFFER[0].PITCH | - | 0x0 x2 | - |
| 0x8906 | RB_MRT_FLAG_BUFFER[1].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8908 | RB_MRT_FLAG_BUFFER[1].PITCH | - | 0x0 x2 | - |
| 0x8909 | RB_MRT_FLAG_BUFFER[2].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x890b | RB_MRT_FLAG_BUFFER[2].PITCH | - | 0x0 x2 | - |
| 0x890c | RB_MRT_FLAG_BUFFER[3].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x890e | RB_MRT_FLAG_BUFFER[3].PITCH | - | 0x0 x2 | - |
| 0x890f | RB_MRT_FLAG_BUFFER[4].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8911 | RB_MRT_FLAG_BUFFER[4].PITCH | - | 0x0 x2 | - |
| 0x8912 | RB_MRT_FLAG_BUFFER[5].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8914 | RB_MRT_FLAG_BUFFER[5].PITCH | - | 0x0 x2 | - |
| 0x8915 | RB_MRT_FLAG_BUFFER[6].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8917 | RB_MRT_FLAG_BUFFER[6].PITCH | - | 0x0 x2 | - |
| 0x8918 | RB_MRT_FLAG_BUFFER[7].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x891a | RB_MRT_FLAG_BUFFER[7].PITCH | - | 0x0 x2 | - |
| 0x8c00 | RB_2D_BLIT_CNTL | a6xx_2d_blit_cntl | 0xf00280 x1 | 0x5f00580 x3 |
| 0x8c01 | RB_2D_UNKNOWN_8C01 | - | 0x0 x1 | 0x0 x3 |
| 0x8c17 | RB_2D_DST_INFO | a6xx_2d_surf_info | 0x302 x1 | 0x5 x3 |
| 0x8c18 | RB_2D_DST | waddress align=64 | 0x24_0048c000 x1 | 0x24_03381000 x1; 0x24_04976000 x1; 0x24_023f4000 x1 |
| 0x8c1a | RB_2D_DST_PITCH | uint | 0x1c x1 | 0x1 x3 |
| 0x8c1b | RB_2D_DST_PLANE1 | waddress align=64 | 0x00_00000000 x1 | 0x00_00000000 x3 |
| 0x8c1d | RB_2D_DST_PLANE_PITCH | uint | 0x0 x1 | 0x0 x3 |
| 0x8c1e | RB_2D_DST_PLANE2 | waddress align=64 | 0x00_00000000 x1 | 0x00_00000000 x3 |
| 0x8c2c | RB_2D_SRC_SOLID_C0 | - | 0x0 x1 | 0x0 x3 |
| 0x8c2d | RB_2D_SRC_SOLID_C1 | - | 0x0 x1 | 0x0 x3 |
| 0x8c2e | RB_2D_SRC_SOLID_C2 | - | 0x0 x1 | 0x0 x3 |
| 0x8c2f | RB_2D_SRC_SOLID_C3 | - | 0x0 x1 | 0x0 x3 |
| 0x8e01 | RB_UNKNOWN_8E01 | - | 0x0 x5 | 0x0 x5 |
| 0x8e04 | RB_UNKNOWN_8E04 | - | 0x100000 x5 | 0x100000 x5 |
| 0x8e07 | RB_CCU_CNTL | - | 0x40000288 x5 | 0x40000288 x11 |
| 0x8e09 | ?UNK_8e09 | - | 0x4 x3 | 0x4 x3 |
