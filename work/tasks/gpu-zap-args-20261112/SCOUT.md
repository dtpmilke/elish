# SCOUT ZAP-аргументы (p1c 52ad1a14, VA=0x140000000+RVA)
Поправка: 0x2b4ee4 в hw-init 0x2b4be0 (0x2b4040 зовётся из 0x2b5444). 0x2b4578 = SET_PROTECTED_MODE(1) (0x70df0001), ME_INIT (0x70c8000b) эмитит 0x2b9698 @0x2b4508.
1) Вызовы ZAP [факт, дизасм]: [ctx+0x160](x0=[ctx+0x80], x1=[ctx+0x1408], w2=IOCTL, w3=0, w4=1, x5/w6=вход, x7/[sp]=выход); цель не установлена.
- Load @0x2b93e8: 0x9c41241c; вход sp+0x30, 0x21c Б = GUID c7e8fde3-884c-42c4-8226-bbd6af3e2281 (GFXSUC) + u32 0xd (PAS) + WCHAR[260] имя .mbn (8280.mbn при [ctx+0x1138]=0x5002b2); выход 8 Б sp+0x28 (не читается).
- Auth @0x2b94a0: 0x9c412410; вход=выход sp+0x20, 4 Б, нигде не записан. qcpil FUN_14000ad20 шлёт SCM 0x2000205 (AUTH_AND_RESET).
- Адрес/размер qcdx не передаёт: берёт qcpil из реестра GFXSUC (E4, CHECKPOINT:203/357) = 0x86820000/0x1000. DT live.dts (bb697677) :39999 pil_gpu_region 0x8681a000/0x2000, но у kgsl-hyp (:38212) нет memory-region, phandle 0x649 не используется; downstream PIL: dma_alloc. Значимость [гипотеза] низкая. ELF: PT_LOAD paddr 0x5000 size 0x68c, влезает.
2) После ZAP [факт]: сброса нет. TSB 0xf800-02 до ZAP; CP_PROTECT; 0x2b4040: RB, INSTR_BASE, SQE_CNTL=1, CHICKEN_DBG; кольцо: ME_INIT, PROT(0)+WFI, REG_TO_MEM x3, PROT(1), SECURE_MODE 0+WFI, одно WPTR. 0xf803/0xf810, CP_MISC_CNTL не найдены. kgsl/Linux: ME_INIT+idle, ZAP при работающем CP, SECURE_MODE отдельно.
3) RBBM_STATUS 0x800005: бит0 CP_AHB_BUSY_CX_MASTER, 2 CP_BUSY, 23 GPU_BUSY_IGN_AHB. В RBBM_INT_0 бит23 = RBBM_HANG_DETECT (другой регистр).
4) Ранг [гипотезы]: (1) ZAP до старта CP (E1c); (2) ZAP не привязан к GPU: PAS-путь qcpil; (3) GX/GMU не снимались; (4) SQE 0.93<0.95; (5) TSB.
Проба (чтение): ba e1 на 0x2b93ec и 0x2b94a4 (ставить из .text-точки 0x18d18, w1=0xf800): w0, dq @sp+0x28, dd @sp+0x20. 
