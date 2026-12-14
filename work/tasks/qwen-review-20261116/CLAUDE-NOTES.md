# Сверка обзора qwen (Клод, 2026-11-17 01:15)

- §1.1 (0x4fa ослепляет кольцо) — **подтверждено** OD1: при DisableExternal=4 в L0 45 записей, 0x4fa нет.
- §3.2 (ветка 0x71 не пишет PDC/TCS/RSCC) — **для A650 опровергнуто** (audit-20261117/A-gmu-wake.md): pdc_in_aop=true, kgsl сам не пишет TCS1/TCS3/PDC-seq; RSCC и SEQ_START у qcdx как у kgsl. Реальные расхождения: нет FAL10 (снят нашей v2m), GENERAL_7 0x1e730 в ветке 0x71 не пишется, ENABLE_PDC без бита 31.
- §3.3 (дыра под ZAP/GFXSUC) — **опровергнуто** (B-memmap.md): 0x8681a000–0x86900000 внутри «PIL Reserved» UEFI. Побочно найдено: AOP 0x80600000 и disp_rdump 0xB0400000 отданы Windows как ОЗУ.
- §1.2 (2858/2882 как мост дисплей→GMU) — **ослаблено**: в OD1 2858/2882 стоят в обычном пути TDR (слот +0x250, похоже ResetEngine) без молчания GMU (C-od1-early.md).
- §2.2 EnablePreemption=0 и §2.3 UCHE_GMEM_RANGE — не проверены, в очереди.
