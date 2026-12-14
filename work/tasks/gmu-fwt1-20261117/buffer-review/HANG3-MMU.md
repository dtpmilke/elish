# HANG3: wrapped ring, first incomplete batch и четыре HFI timeout

**Уникальный первый незавершённый batch b66 восстановлен из сохранённых bytes без предположения initial prefix0x25.** Он сам меняет root с унаследованного ff7d7000 на154ff1000, выполняет предусмотренный TTBR0 REG_TO_MEM и ссылается на IB **29_002f0000 длиной127hex DWORD =49cbytes**, одну4KiB page. Requested root и readback совпадают с новым root. Для причины всё ещё нужны PTE и actual IB/resource bytes: на HANG3 физического чтения не было.

Четыре497/c88 — реальные timeout wait и последующая ветка неуспеха четырёх vote attempts; имеющиеся логи не различают отсутствие ACK от позднего ACK с ненулевым reply field. Они не доказывают непрерывную остановку GMU. К HANG накоплено completedb65=2917 отправок, а текущая незавершённая —2918. Это доказывает большой прогресс GPU command stream, но само по себе не измеряет живость GMU HFI на момент HANG.

Review целиком офлайн. `analyze_hang3_wrapped.py` читает saved H/ring/readback/logs и exact p1x; полный вывод `hang3-wrapped-raw.txt`. Broker/adapter/preset не изменены, транспорт/устройство не вызывались. Отдельно по согласованному source contract уточнён HANG3/README: authoritative H выводится из event chain; старый HOBS не является prerequisite и никогда не служит fallback.

## 1. Съём и его пределы

Источник: `work/runs/hang3-20261118-{H,gpuring,mmu-readback,ring-hang-l0/l1/l2,kd.log,capture-epoch.json}`. Epoch содержит BootId1, H=ffffdb8f16021000, modulebasefffff801a9be0000, PCfffff801a9bfb798. На real direct stop до logger: w0=afb,w21=b66,w22=b65,status800000. Producer proof и повторный normal ACK register query совпадают. RequestedH13e0=154ff1000, relatedH13e8=6; counter4/start3.

| Артефакт | SHA256 |
|---|---|
|gpuring64KiB|18223eb05fb933050fe624ee93c6b247aa3f67800490ff6bb6c51010d20823e8|
|H1c00|6e6f90264de6141470137c51b2a22553ac3c9fb35e5d863a2b021594e839a05a|
|readback18|86469b57f1d1b02014567a3e2c5052e8fb5783d795307ad251bd388cf83e22a7|
|L0|e610d188effcce1f3cb95df00e097214d9ada07e5342357e0b13d58749cd8ce7|

Broker вернул optional_aborted `ring epoch/prefix layout not supported`, два transport calls, pages/walks empty: **ни !pfn, ни !dq не выполнялись**. Это ожидаемая граница принятого HANG2 decoder, не отсутствие команд/событий. Readback tuple: `{154ff1000,00010001ffdd9000,adadadad90191059}`. Его TTBR1/TTBCR — стартовые чтения; highADAD третьего qword намеренно не записывается, как доказано HANG1. Не интерпретировать его как partial write.

В накопительном kd.log использовать новый HANG3 segment; старые error/stop markers от других boot не суммировать. Чёрный экран пользователя после resume и поздний CP-ERRc3 относятся к следующей фазе; они не входят в pre-HANG error ring и не переопределяют первый пойманный event.

## 2. Почему выбор batch однозначен

Офлайн decoder проверяет каждый exact70c48006 COND_EXEC marker, но не принимает его одного как доказательство batch. Проверки по actual bytes:

1. COND payload `{28,80,28,80,ffff,1}`; затем type7 NOP-envelope. Длина тела берётся из NOP count, а не из расстояния до случайного следующего marker.
2. Каждая вложенная packet граница помещается в declared body; opcode входит в observed/verified set. Type7 header/opcode/count odd parity проверена по локальному `adreno_pm4types.h:157–193`.
3. Ровно один start MEM_WRITE `{0,80,F}`, один CACHE_FLUSH_TS `{80000004,8,80,F}`, один IB, terminal CONTEXT_SWITCH_YIELD заканчивается ровно на конце тела. Start и completion payload fences равны.
4. Получено **200 valid batches**, invalid candidates0; все fences уникальны и составляют непрерывное множество **aa0..b67**. Из них ровно один имеет F=b66.

Точное локальное окружение (смещения в DWORD относительно начала ring):

| Fence | Start | End exclusive | Root update | IB |
|---|---|---|---|---|
|b65|1320|1370|нет; inheritedff7d7000|29_00800000 +aDWORD|
|**b66**|**1370**|**13d6**|**154ff1000**|**29_002f0000 +127DWORD**|
|b67|13d6|1426|нет|29_001d0000 +e6DWORD|

Предыдущий batch заканчивается ровно на active marker, следующий начинается ровно на его конце. Это устраняет необходимость угадывать hardware RPTR/WPTR/head для выбора active по captured w21/w22. Startb66 и completedb65 — RAM progress words, загруженные IRQ handler1b2bc..2c4, а не placeholders d9/da. Они показывают незавершённую отправку; не доказывают точный CP PC внутри её IB.

### Доказанный wrap, не догадка о head

Physical order: b2a..b67 лежат0..1426; старшие physical offsets1450..3fc8 содержат aa0..b29. В3fc8 находится **70100037**: NOP payload37, то есть header+payload38words заканчивается точно на4000. Last two payload words — `f1e2d3c4,3fc8`. Это не batch и не исполняемые вложенные packets.

Exact p1x SHA2569a261773…: allocator1aac8 вызывает1a998 перед wrap.1a9b4..1a9c4 вычисляет remaining ring words−1;1a9f8/1aa04 записывают NOP header,1aa14..1aa38 — diagnostic marker/old offset в конец его payload;1aa3c обнуляет producer write offset. Это точно согласовано с observed tail.

Следовательно permitted adjacency bridge **b29(end3fc8) → verified NOP to physical end → b2a(start0)** восстановлен по bytes и source. Обратная цепь от active содержит199batches aa0..b66. Не требуется объявлять newest physical slot=head. Конец b67=1426 — конец последнего полного распознанного batch; gap1426..1450 содержит старые/неполные bytes и сам по себе не доказывает runtime WPTR или отсутствие ещё не опубликованного batch.

## 3. Root и прогресс внутри b66

Последние root switches перед событием: b5b→ff7d7000, b5f→154ff2000, **b61→ff7d7000**, затем **b66→154ff1000**. b62..b65 не меняют root. Source packets active b66:

| DWORD | Packet |
|---|---|
|1378|MEM_WRITE startb66 →80_00000000|
|137e|SET_PROTECTED_MODE0|
|1380/1381|WAIT_FOR_IDLE / WAIT_FOR_ME|
|1382|SMMU_TABLE_UPDATE `{54ff1000,1,0}`|
|1386/1387|WAIT_FOR_ME / WAIT_FOR_IDLE|
|1388|op43 `{40000,0,0}`|
|138c|EVENT_WRITE31|
|138e|REG_TO_MEM `{4002a008,22000,80}` →TTBR0 readback|
|1392|SET_PROTECTED_MODE1|
|13aa|INDIRECT_BUFFER `{2f0000,29,127}`|
|13c0|CACHE_FLUSH_TS completionb66 →80_00000008|
|13d1|terminal YIELD|

Full root in TABLE_UPDATE=154ff1000; third payload0 is CONTEXTIDR, not legacy decoder's printed ASID. Same root is in H13e0 and readback first qword. Under ordinary sequential ring execution/visible completed writes, previous rootff7d7000's readback should have completed before completedb65; new readback154ff1000 therefore supports execution through **b66's root-update/readback** even though b66 completion has not occurred. This is stronger than matching a CPU requested root alone.

Limits remain: bytes are observations, CPU break does not freeze GPU; no current-IB/RPTR snapshot is present, so readback plus start fence does not prove CP entered/finished IB13aa. It could stop on later state/IB/event/drain stages. Root match does not prove valid PTE, TLB invalidation, page-table visibility or correct UCHE state. Count3 TABLE_UPDATE still differs from native A650 count4; progressed ring/readback is not proof of incompatibility or permission to patch it.

## 4. Что доказано о497/c88

L0 has37records/256slots, not full. Four paired records from exact callsites:

| Log seq | Request seq | Events / return RVAs |
|---|---|---|
|20565/20566|24hex|497 @2bec5c / c88 @2bdcd0|
|20861/20862|25hex|те же|
|21213/21214|26hex|те же|
|21593/21594|27hex|те же|

There is also bd3 at20687; no earlier afb/adb/5ab/5b9/5d4/reset2858/2882 in this saved L0. Current afb has not yet logged because stop is before1b798 BL. L1 is full48records and cannot prove older-event absence; L2 is zero.

Exact current p1x disassembly in raw output establishes two separate decisions:

- 2bec28 compares KeWaitForSingleObject result with102. Only equality increments H196c and emits497. After request-list cleanup,2becdc..2bece4 changes return to0 **if request+28 reply pointer appeared**. Thus counter alone permits late reply recovery.
- Caller2bdc98 calls this wait helper.2bdca0 jumps to c88 if returned w19!=0. If w19==0,2bdca4..2bdcac inspects DWORD[reply+8] and jumps to the same c88 if nonzero. Only w19==0 **and** reply+8==0 skip c88. c88 path2bdcd0 sets caller resultw23=0 (failure/false); it does not itself reset the whole GPU.

Therefore the observed **paired c88 rules out the simple late-ACK-success path with reply field0 for these four calls**. It is consistent with either wait returning102 after no accepted reply pointer, or a late reply accepted by the helper whose reply+8 is nonzero. The actual w19/reply bytes/request ownership/queues are absent, so choosing between them — or claiming ACK never arrived later — is impossible from these files. Linux KGSL `kgsl_hfi.c:334–347` independently places ACK error at results[2], but qcdx's actual nonzero test above is the evidence used for this result.

No GMU log/HFI queues/request snapshots were captured here. Completed GPU submitsb65=2917 refute a claim that the entire render command stream never became operational, but cannot prove GMU IRQ/queue liveness at HANG. Nor does counter4 prove continuously stalled GMU: four failed vote attempts and later rendering progress are compatible. Preserve that distinction; do not relabel these four requests as benign successes or as global fatal shutdown without the missing request/reply evidence.

## 5. Следующий конкретный различитель / bounded parser proof

For a later reviewed broker update, **do not merely delete the prefix gate**. Replace it with the evidence checks in §2: exact envelope boundaries/parity/terminal yield, unique current fence, physical adjacency and predecessor fence, root update found in active or a uniquely chained predecessor. Permit a physical-end bridge only through an exact valid NOP-to-end matching wrap source; never sort arbitrary fence values as proof of chronology. Duplicate active candidates, overwritten/incomplete body, ambiguous predecessor/root or unsupported wrap shape must remain optional-abort before physical reads.

This specific capture needs no backward root guess: root is in active b66 itself and agrees with requested/readback. Existing PFN/cache/page machinery can then be reused unchanged after independent implementation review. This report only provides offline proof and analysis decoder, not a transport-enabled update.

Concrete next RAM bundle on an equivalent stopped event: derive its own current full IB/root from captured bytes, then OS-RAM/PFN/cache-gated walk. For **historical HANG3** under startup TCR39-bit/4KiB:

- Root154ff1000; fullIB29_002f0000; L1=a4,L2=1,L3=f0; **L1 entry PA154ff1520**.
- Capture one actual IB page and its **49cbytes** range `[29_002f0000,29_002f049c)`, following only valid table/block/leaf descriptors. All addresses are historical and must be rederived for any new boot.
- Previous completed b65 fullIB29_00800000 lengthaDWORD belongs to previous root**ff7d7000**, not active root. If used as optional comparison, walk it under its own root (L1=a4,L2=4,L3=0), not blindly under154ff1000.
- Invalid active IB PTE: retain descriptors and allocation/lifetime evidence; do not infer staleTLB solely from invalidity. Valid IB: decode actual shader/state/resource/nested-IB references and walk only selected relevant RAM pages. Root transition ff7d7000→154ff1000 plus later state retention is a concrete investigation boundary, not yet a cause.

There is no captured HANG3 FAR/faultbuffer/PTE/IB content. Do not use HANG2's FAR9_01260000 or TTBR01_6aaa1000 to fill that gap. The first-either producer remains necessary; future SMMU and HANG snapshots must retain their distinct epochs.
