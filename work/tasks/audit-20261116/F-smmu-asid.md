# Аудит F — SMMU GPU, ASID и TLB при смене корня (скаут elish-research abbe9d684b7f68076, 2026-11-16 ~20:05; сохранено координатором)

**Вывод.** «ASID 0 у всех процессов» — НЕ отклонение от Android: в DT планшета у GPU-SMMU стоит qcom,no-dynamic-asid, у kgsl все per-process таблицы тоже делят один ASID. Гипотеза «TLB не сбрасывается» сводится к вопросу, сбрасывает ли a650-SQE TLB на SMMU_TABLE_UPDATE с 3-словным пакетом. Для симптома 1 это маловероятно, для симптома 4 возможно. Прямых доказательств «за» и «против» нет.

## 1. kgsl / arm-smmu
- [факт] data/share/live.dts:11783 qcom,no-dynamic-asid → arm-smmu.c:2409-2410 asid = cbndx+1 для всех динамических доменов. kgsl_iommu.c:1319-1355: per-process домен получает тот же CB (ctx->cb_num) и PROCID = pt->name.
- [факт] arm-smmu.c:4122-4126: DOMAIN_ATTR_TTBR0 = ttbr | asid<<48 (ASID в битах 31:16 второго слова пакета). Третье слово — CONTEXTIDR (метка трассировки, TLB не тегирует). Четвёртое — cb_num = cbndx. Mainline v6.6 a6xx_gpu.c:133 — CONTEXTBANK(0). **kgsl_iommu.c:1212-1226 SCM-вызовом открывает CP апертуру этого CB.** В DT qcom,gpu-offset=0xa8000 (CB0), qcom,protect=0xa0000+0xc000.
- TLB: у a3xx явный TLBIALL; CPU-путь kgsl_iommu.c:2113-2160: TTBR0, CONTEXTIDR, TLBIALL, TLBSYNC, опрос TLBSTATUS. У a5xx/a6xx через CP явного TLBI нет, только комментарий «CP switches the pagetable and flushes the Caches» [г: TLB сбрасывает прошивка]. При unmap TLB сбрасывает CPU (TLBIASID / TLBIVA).
- TCR [факт] = 0x90191059: T0SZ=T1SZ=25, EPD0=EPD1=0, A1=0 (ASID из TTBR0). TTBCR2 не читался.
- SCTLR 0x2069: M, CFRE, CFIE; CFCFG=0 (без stall), HUPCF=0, ASIDPNE=0. У downstream (arm-smmu.c:2360-2394): CFCFG, CFIE, CFRE, AFE, TRE, ASIDPNE, M.
- Листья nG=1 — записи тегируются ASID.

## 2. qcdx / qcsmmu
- [факт] Эмиттер 0x1dfb8 пишет 70d38003, lo, hi=lsr x2,#32, 0. ASID (hi[31:16]) = 0 во всех кольцах; «asid=0» в gpuring.py — на деле CONTEXTIDR. Четвёртого слова нет. Корень попадает в CB0 (REG_TO_MEM 0x2a008). Кадр не рассинхронизируется.
- [факт] 0x1e098 — 12 слов: PKT4 reg 0x2a186 (CB0 TLBIALL)=1; PKT4 0x2a1fc (TLBSYNC)=1; CP_WAIT_REG_MEM 70bc8006 {3, 0x2a1fd(TLBSTATUS), 0, 0, 1, 1}; WFI. Вариант 0x12186 — битом 17 [H+0x1080].
- [факт] Единственный вызов 0x1c93c; взаимоисключающ с 0x1c918. TLBIALL идёт только при том же корне и [sp+0x18]≠0. **При смене корня сброс TLB в кольцо не попадает — qcdx рассчитывает, что 0x53 сам сбрасывает TLB.**
- [факт] Обработчик оп.12 (0x27cba0) сначала вызывает метод vtable+0xc0 объекта [A+0xc50] ("GraphicsPerProcessPT" [г]); при возврате 0 выходит, ничего не построив. Что делает метод — не установлено.
- [факт] В 6 дампах колец (1039 батчей) TLBIALL и 70bc8006 — 0 штук, при 989 оп.12 в E1cy. Кольцевой TLBIALL на практике не исполняется; FLUSH_TLB закрывается методом +0xc0.
- [факт] В кольце e1cy fence 72→73 оба батча со сменой корня на тот же корень [г: 0x53 используется и как «принудительный сброс»].
- qcsmmu: CB-хелперы только TLBIALL (+0x618, 0x12d50, 6 вызывающих), TLBSYNC (0x12da8), TLBSTATUS (0x12e00). TLBIASID/TLBIVA нет. Смену корня qcsmmu не видит.

## 3. Оценка гипотезы
- Против [г]: общий ASID — штатный режим Android; дизайн qcdx опирается на сброс в 0x53; сбой 1 — промах TLB (обход с L1 нового корня), устаревшая запись его не создаёт; в E1cz сбой через 0,21 с после unmap+FLUSH_TLB — CPU-сброс работает.
- За: служебный IB включает VS/FS при старом OBJ_START на каждом переходе; SQE a650 рассчитан на 4 слова, у qcdx 3; поведение SQE неизвестно.
- Симптом 4: одинаковые VA IB в разных процессах частые (e1cy fence 110→111: корни db7fb000→ba22f000, IB 0x29_001f7000 подряд). Без сброса CP исполнил бы чужой IB.
- Грубо [г]: для симптома 1 вклад TLB ≤15 %, для 4 около 20 %.

## Одна проверка (без записей в MMIO)
Non-stopping счётчики на qcsmmu8250+0x12d50 (TLBIALL) и +0x12da8 (TLBSYNC), для первых ~20 — lr; сравнить с числом оп.12. Попаданий ≈ оп.12 → FLUSH_TLB реально делает TLBIALL на CB; вопрос только к SQE на 0x53. Попаданий ≈ 0 → TLB не сбрасывается нигде, кроме 0x53; тогда кандидат правки = вызов блока 0x1e098 (12 слов, уже работает внутри PROT0) сразу после SMMU_TABLE_UPDATE.

## Не удалось
Метод +0xc0 объекта [A+0xc50]; обработчик 0x53 в a650_sqe.fw (нет дизассемблера afuc); TTBCR2; msm_iommu.c нет в data/; какой qcsmmu на планшете.
