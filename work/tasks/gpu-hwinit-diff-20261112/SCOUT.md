# SCOUT hw-init A650: kgsl vs qcdx p1c (52ad1a14, 0x65a001/A690-ветка)
Полная таблица: TABLE.md. VA=0x140000000+RVA.

Вывод: [факт] ME_INIT, ROQ, MEM_POOL, UCHE write/trap/thru, FILTER/WAYS, AHB, APRIV 0x6e, bicubic, 43 hwcg-значения равны kgsl. Различия: A690-таблицы и A660-регистры, порядок.

(A) kgsl-only: TSB_CNTL 0xF803=0, GMU power-counter/CX_BUSY_MASK, INT_0_MASK, UCHE_GBIF_GX_CONFIG(DT) - не найдено в 0x2b4be0/0x2b4040.

(B) значения: GBIF 0x50620/QOS 0 (kgsl 0x71620/3); PC_DBG_ECO 0x800200 (0x300200); hwcg: TP0 0x22222222, VFD mode/delay 0x22222222, DELAY_TSE 0, HYST_TEX 0, RBBM_CLOCK_CNTL 0x8aa8a282 (0x8AA8AA82), CGC_MODE 0x20200 (0x20202), WFI 0 (2); protect +26,28,30..33,+47; CP_PROTECT_CNTL 0xf затем 0xb; CP_RB_CNTL BLKSZ 1 (kgsl 2); HANG_INT 0x44ffffff (0x4003ffff); TSB base/size.

(C) qcdx-only: CP_CHICKEN_DBG 0x841=0x28801 (0x2b42a4); 0x9B2=0x3ffff; UCHE_CMDQ_CONFIG 0xE3C=0x66906 (mainline только A660); CP_LPAC_FIFO 0xB34; 0x5FF; UCHE_GMEM_RANGE 0xE0B-E (kgsl/mainline на A650 не пишут); RBBM 0x534; 0x8E50=1.

Порядок: [факт] hwcg, 0x50b, 0x500 qcdx пишет ПОСЛЕ кольца (0x2b5494, только при успехе idle), kgsl - до; ZAP у qcdx до SQE.

Топ-5 (гипотезы): 1) CP_CHICKEN_DBG 0x28801; 2) UCHE_GMEM_RANGE (runtime [ctx+0x1154/0x1158] не снимались); 3) 0x9B2 + UCHE_CMDQ_CONFIG; 4) GBIF QSB/QOS (правка A680-таблицы); 5) порядок/состав кольца (ZAP до SQE, всё одним кольцом).

Не проверено: DT elish, runtime-значения, GMU-путь 0x2bc680, имя 0x9B2.
