# S1 — qcpep и PEP-путь GPU (аудит 2026-11-16)
Метки: [факт] — файл:строка/адрес, [г] — гипотеза. Устройство не трогалось.

## 0. Главное
1. **[ctx+0x268] — НЕ PEP-колбэк** (поправка к E-gmu-hfi:20, nokd/PLAN:155 п.в). [факт] Дамп C:/kd/log/z2b-ctx.bin (04.11): [ctx+0x198]=B+0x26c770 (то же 0x26c770, что PLAN:130) => B=fffff803`73600000; [ctx+0x268]=B+0x6080, соседи [ctx+0x250..0x260]=B+0x5df0/0x5f00/0x5fb0 — функции самого qcdx. qcdx+0x6080(handle,тип,знач): 0x5350 находит узел, при [адаптер+0x49e4]==1 пишет знач в [узел+0xcc0][тип] (учёт для NodePerfData); трасса 0x4c50 только при [0x1c6a80]&1 (в образе 0x8958, бит0=0). Возврат не читается (0x2bdb44/0x2bdba0). qcpep/PoFx/RPMh не вызываются. (Z2b снят на v2m; RVA p1* те же [г].)
2. **Реальная связь qcpep->GMU — содержимое BW-таблицы.** [факт] qcpep 0x51110 строит интерфейс GUID 99f8bbdb-...-d76c (Size 0x38): fn0=0x45690, fn1=0x454e0, fn2=0x33c0 (ret 0). qcdx 0x2b77d0 зовёт fn1 (узлов <=6), затем fn0 (12-байтные записи) и копирует первый dword каждой в [ctx+0x15f8..]; маршрут в qcpep: 0x45348 -> 0x12f1f0, узлы по 0xcc Б. [г] записи = {addr,data,wait}, как cmds[] в kgsl_gmu.c:789-825. То есть адреса/данные BCM, которыми GMU голосует сам, берутся из таблиц qcpep SM8150 с нашим ремапом имён (icb3).

## 1. Каталог (у qcpep лишь v2a, v2b, v2bmin, v2c, v2d, v2e; «v2d…v2n» в записях — qcdx; qcdx-«v2a» 04.11 = 425BF182)
| Правка | Что обходит | Стоит? | Влияние на GPU/GMU |
|---|---|---|---|
| База 1216D3CA (232 участка к вендору 934DE258): GPUCC 0x02c9..->0x03d9.., 0xff7f0 nop (ждать RCG), 0xf5ccc ret0, 0x5c50 ret, 0x101e80 ret (похоже на общий assert, ~300 вызовов) | клок-таблицы SM8150 | да, с 05.11 | да [г]: F0/F1 GPU0 (cx_gdsc, cx_gmu 200 МГц, memnoc) |
| icb3: 9 имён BCM (SH2->SH5, SH3->SH4, SN3->CO3, SN4->SN3, SN8->SN6, SN9->SN7, SN11->SN8, SN14->SN12, SN15->SN11) | в cmd-db нет SN14/15, арбитр state=1 | да (merged) | **да**: BCM в BW-таблице GMU и CPU-голоса |
| GEM 0x1c5bf8 0x9680000->0x9100000 | карта NoC SM8150 | да | косвенно |
| QoS ret 0x1315b8 (вызовы 0x13214c init, 0x132ba0, 0x133680 commit) | QoS по смещениям SM8150 | да | QoS GFX3D не пишется; на ack вряд ли [г] |
| B2 0x12f0b0 cbz->b | replay голосов -> сброс (RUN12-14) | да | BCM не пересинхронизируются после init [г] |
| LPI (0x215624 nop, 16 handler=0, 0x80b54) | PPM/idle CPU | да | нет |
| v2b-min/v2c (PLL kona) | DISPCC PLL | нет (снят 05.11) | нет |
| v2d (0x130ae4/0x130b1c skip нулевых BCM), v2e | пропуск голосов | нет | **v2d ломал 0x41e** (CHECKPOINT:217) |
| 0x145938 AOP load_state->ret | AOP | **нет в файле**; пресеты qcpep не трогают [факт] | штатно |
| SSDT pep12c: 12 компонентов (2-11 пусты); H1MD F0 = cx_gdsc+4 клока+cx_gmu 200 МГц+BUSARB GFX3D->EBI1 (1,0), F1 снимает; PSTATE пусты, импульс cx_gdsc_wa_gemnoc удалён; MMU1._PS0 поднимает CX, _PS3 пуст; DCVS Enable 0->1 | PoFx 0x14E/0x15 | да (образ e3a1ea06) | да; **с 12.11** (раньше PEP GPU0 не владел) |

**Какой qcpep стоит:** по записям merged E5048729 (unsigned 10aecd0d), CHECKPOINT:358,368 (07.11); позже установок нет (S3 «1216D3CA/05.11» устарел). Diff 1216D3CA->merged = 34 участка (icb3, GEM, QoS, B2, LPI) [факт]. Диск не проверялся [г].

## 2. След 04.11 — три разных события
- (а) CHECKPOINT:65-82: state=1, BW-таблицы нет (не HFI-таймаут). Лечит icb3+GEM+QoS+B2 -> state 2/4, BW-таблица w0=0 (11 уровней), HFI проходит (GPU-RUN16).
- (б) :111 Z2/Z2b: 0x41e без ack после GFXSUC в пуле, ICB-правки те же => не ICB (H-open-items:31 связывает неверно). Z3 без GFXSUC, E1, E4 (0x86820000/0x1000) — GMU жив. Оговорка Z2:73-77: ключ варианта B мог не попасть на диск.
- (в) :217: qcpep v2d -> 497 args=3, с v2a w23=1: единственное прямое свидетельство влияния BCM-голосов APPS на ack 0x41e.
Сломано ли снова: icb3/GEM/QoS/B2 в merged, v2d не стоит, GFXSUC E4 по записям [г]. Но 497->c88 теперь на 9/0xa через минуты, а не на первом голосе — иной режим.

## 3. Три проверки (по «дешевле/больше различает»)
1. **Чтение диска:** sha1 qcpep8250.sys (System32\drivers и DriverStore qcpep.wd8250.inf_arm64_5946bbfc6d49db89) = E5048729; GFXSUC={0x1000,0x86820000,0x1000}; qcpep\Parameters (EnableACPILPIPEP, DisableSystemLPM, EnableProcessorManagement, DisableBWMonBusDCVS). Закрывает «регрессию 04.11».
2. **Снимок на первом 497** (к плану E): [H+0x15e0] 160 dw, массив адресов [H+0x15f8..], [H+0x1874]; голоса SH0/MC0 арбитра ([узел+0x88], как :217). Сверить с cmd-db SM8250 (мой разбор aop_a.img@0x1e4e0: ACV 0x5007c, MC0 0x50000, SH0 0x50004, SH4 0x50014, SH5 0x500cc, CN0 0x50074) и Android msm-bus grp3d (live.dts:38290: master 0x1a -> slave 0x200, 12 строк, макс. индекс 0xb). Набор BCM в kgsl не зашит — берётся из msm-bus.
3. **Офлайн-декод маршрута GFX3D->EBI1 в qcpep:** узлы 0xcc Б, записи 12 Б с +0xc (число в +4), дедуп по первому dword в 0x45690. Выход: список BCM и формула data после icb3; нейтральные SH5/SH4/CO3 не должны попасть на путь GPU.
