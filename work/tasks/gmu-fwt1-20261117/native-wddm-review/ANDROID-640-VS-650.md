# Android downstream KGSL: A640 рядом с A650

Это половина матрицы **одного Linux downstream**, используемого Android. Она не сравнивает Android с отдельной ОС Linux: upstream DRM/msm/freedreno — другая реализация и проверяется отдельно. Здесь нет нового runtime-наблюдения и нет вывода о причине HFI по одним исходникам.

## Версия и границы

Локальный `data/share/drv/linux-ref/xiaomi-elish-r-oss`: Linux **4.19.113**, git HEAD **52a2f180865f8368828985d6384130acd093fa93**, origin `https://github.com/MiCode/Xiaomi_Kernel_OpenSource`. `git status --short` по шести основным исследованным файлам пуст. SHA256 всех использованных файлов и извлечённые профили находятся в `ANDROID-640-VS-650.json`.

Ниже `K/` означает `C:/elish-pc/data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/`. Имена firmware взяты из таблицы KGSL; это **не** утверждение о равенстве содержимого разных версий firmware и не SHA самих firmware-файлов.

## Какая ревизия у нашего планшета

Свежий read-only capture координатора `../android-revision-20261118.json` сообщает **Adreno650v3** из двух sysfs paths (`/sys/class/kgsl/kgsl-3d0/gpu_model`, `/sys/kernel/gpu/gpu_model`). Это согласуется с архивным DT `qcom,chipid=0x06050002` в `data/xe/elish-gpu/ANDROID_LIVE.md:8`. Формат в `K/adreno.c:3978–3988` выводит суффикс `v(patch+1)`, т.е. patch2 печатается как v3. SoC `revision=2.1`, `soc_id=356` — отдельные идентификаторы платформы; они не означают GPU v2.1.

**Наша v3 покрывается entry с именем `adreno_gpu_core_a650v2`, а не entry patch0.** `_get_gpu_core` возвращает первое совпадение (`K/adreno.c:712–729`); gpulist ставит patch0 перед ANY_ID (`K/adreno-gpulist.h:1506–1507`). Для chipid06050002 первая запись не подходит, следующая ANY_ID подходит. В этом profile PREEMPTION, ACD, LM и APRIV объявлены. Имя C-структуры `a650v2` не является выводом «на планшете GPU v2».

Граница свидетельства: свежая sysfs-идентификация прочитана успешно; свежий отдельный chipid sysfs отсутствует, чтение свежего DT получило Permission denied. Поэтому raw chipid06050002 здесь остаётся архивным значением, подтверждённым согласованностью с новой model string, а не новым чтением DT или raw silicon register.

## Проверенная таблица

| Блок | A640 | A650 patch0 / таблица `a650` | A650 `a650v2` ANY_ID entry, включая нашу v3 | Значение для Windows-переноса |
|---|---|---|---|---|
| GPU identity | `6,4,0,ANY_ID` | `6,5,0,0` | `6,5,0,ANY_ID`, стоит после patch0 entry | Реальный chipid/revision выбирать до caps; `ANY_ID` — fallback таблицы, не доказательство конкретной ASIC-ревизии |
| Firmware | `a630_sqe.fw`, `a640_gmu.bin`, `a640_zap` | `a650_sqe.fw`, `a650_gmu.bin`, `a650_zap` | те же имена A650 | Пакет рабочего A640 не задаёт правильные SQE/GMU/ZAP для A650 |
| Общие features | `64BIT,RPMH,GPMU,CONTENT_PROTECTION,IOCOHERENT,IFPC` | те же | те же | Эти признаки сами по себе не различают 640/650 |
| Preemption | `ADRENO_PREEMPTION` объявлен | **не объявлен** | объявлен | Это software feature policy таблицы; не доказывать по ней отсутствие аппаратного механизма в silicon. Не рекламировать Windows preemption только по имени A650 |
| APRIV / ACD / LM | нет всех трёх | APRIV есть; ACD/LM нет | APRIV+ACD+LM есть | APRIV меняет CP privilege/ring/MMU sequence; ACD/LM требуют feature control/tables, не просто cap bit |
| GMEM / prim FIFO | 1 MiB / `0x00200000` | 1152 KiB / `0x00300000` | то же A650 | Нельзя оставлять размер, ranges и caps рабочего 640 без проверки |
| Hang detect cycles | `0xcfffff` | `0xcfffff` | `0x3ffff` | Отличие есть даже между A650 entry; тайминги Windows не выводить из общей семьи |
| HFI/version | metadata GMU core expected 2.0; реальный HFI version из firmware | то же | то же | **Не** «A640=HFI v1, A650=HFI v2». DCVS format и CORE_FW_START выбираются по `gmu->ver.hfi` в runtime |
| GMU virtual memory | legacy: ITCM0–3fff, ICACHE4000–3ffff, DTCM40000–43fff, DCACHE44000–7ffff | ITCM0–3fff; общий CACHE4000–ffffff; DTCM10004000–10007fff; отдельный DCACHE отсутствует | то же | Это существенное различие адресной модели. Общая NONCACHED_KERNEL область60000000 сохраняется, но старые DTCM/DCACHE адреса непригодны |
| RSC/RSCC | `gmu.reg_virt+0x23000`, старые пять слов sequencer | отдельный `rscc_virt`, другие пять слов | то же | Требуется корректная A650 resource map и ucode; перенести только одинаковые register names недостаточно |
| PDC owner | `pdc_in_aop` default false; драйвер программирует TCS/sequence | `pdc_in_aop=true`: AOP владеет программированием, драйвер всё ещё включает PDC/ставит start address | то же | Порядок и ownership power sequencer сравнивать отдельно от WDDM |
| FAL10 | `veto_fal10` default false | true | true | При старте A650 KGSL пишет1 в CX_FAL_INTF до GMU_COLD_BOOT handling |
| TCM retention | общий cold-boot code: GENERAL_7=1 | тот же GENERAL_7=1 | тот же | Это не новая исключительно A650 feature. Сверять настоящий адрес и все stop/start/reset пути Windows |
| HWCG |49 registers |49 тех же registers; только два значения отличаются | то же | `CLOCK_CNTL_RAC`:05222022→25222022; `CLOCK_HYST_TEX_FCHE`:0→777. Нет основания менять все49 строк как неизвестные |
| Bus register list | variable `a640_vbif_regs`, фактически5 GBIF writes | `a650_gbif_regs`, **те же5 values/registers** | то же | Не объявлять VBIF→GBIF разницей только из имени C-массива |
| Protected ranges / power restore | `a630_protected_regs`32 entries; restore GBIF QOS | `a620_protected_regs`34 entries; restore дополнительно PROTECT47 и5 bicubic weights | то же | Protected windows и power-restore table переносить как отдельные A650 данные |
| UCHE/GMEM | `uche_gmem_base=ALIGN(gmem_size,1MiB)`; start пишет ranges при nonzero | A650-family пропускает это присваивание; start writes conditional on nonzero | то же | Не копировать A640 UCHE GMEM range programming как обязательное для A650 |
| UBWC/cache setup | `uavflagprd_inv=0`; highest-bank-bit из DT/default13 | family path ставит `uavflagprd_inv=2`; A650+DDRtype7 переопределяет HBB=15 | то же | Режим памяти/DDR — входы платформы, не универсальные константы A650 |

Основные ссылки: profiles `K/adreno-gpulist.h:1124–1148,1202–1257,1505–1507`; family helpers `K/adreno.h:1213–1244`; GMU VMA `K/kgsl_gmu.c:42–60,1331–1334`; RSC/PDC `K/adreno_a6xx_gmu.c:69–111,160–188,251–252,275–282`; retention/FAL `K/adreno_a6xx_gmu.c:1055–1075`; HWCG/bus/protect `K/adreno-gpulist.h:726–760,988–1030,1063–1122,1150–1200`; UCHE/UBWC `K/adreno.c:840–842`, `K/adreno_a6xx.c:456–465,549–577`, bank-bit `:138–153`.

## HFI: важная поправка к простой матрице

`gmu_major=2/gmu_minor=0` у всех трёх profiles — запрос версии GMU core в `hfi_verify_fw_version` (`K/kgsl_hfi.c:619–656`). Реальный `gmu->ver.hfi` читается из DTCM в `K/adreno_a6xx_gmu.c:1027–1037`. `hfi_start` выбирает v1/v2 DCVS table, feature-control и CORE_FW_START по этому runtime значению (`K/kgsl_hfi.c:694–777`). `HFI_USE_REG` — DT quirk `qcom,gpu-quirk-hfi-use-reg` (`K/adreno.c:743`), не неизменный признак одного GPU name. Для нашего порта нужны фактические firmware bytes/version и порядок команд, не предположение по номеру GPU.

## Reset, preemption и MMU: что общее, что меняется

Reset при включённом GMU идёт общим `a6xx_reset`: ACTIVE→RESET, clear STARTED, `adreno_start`, возврат ACTIVE (`K/adreno_a6xx.c:1135–1165`). В `gmu_start` SLUMBER и RESET оба приводят к GMU_COLD_BOOT и `hfi_start`; RESET сначала вызывает `gmu_suspend` (`K/kgsl_gmu.c:1637–1678`). Поэтому общая форма reset есть у A640 и A650, но эффективные ресурсы/данные power setup различаются таблицами выше. Наличие общего C-callgraph не доказывает эквивалентность донорского Windows reset.

APRIV имеет практическую MMU-разницу: `adreno_iommu_set_apriv` возвращается без ручного переключения CP_CNTL для targets с ADRENO_APRIV (`K/adreno_iommu.c:146–172`). A650 ставит `CP_APRIV_CNTL` при ring start (`K/adreno_a6xx.c:884–885`); legacy path вокруг preemption pseudo registers выключает/включает CP protection только без APRIV (`:787–801`). Platform setup добавляет CP_RB_CNTL bit27 только без APRIV (`:2412–2413`). Обе семьи объявляют IOCOHERENT; это переводится в `KGSL_MMU_IO_COHERENT` (`K/adreno.c:1481–1482`), а per-buffer IOCOHERENT приводит к IOMMU_CACHE (`K/kgsl_iommu.c:1813–1814`). Из этого не следует, что произвольный Windows allocation/cache alias автоматически корректен.

Preemption требует настоящих IOMMU/save records: `a6xx_preemption_init` отказывает без IOMMU (`K/adreno_a6xx_preempt.c:755–778`), start пишет SMMU record/TTBR/context ID и регистр SMMU_INFO (`:584–613`). Это дополнительный контракт к feature flag. Нельзя превращать одинаковое название capabilities A640 и A650v2 в доказанную совместимость context records Windows.

## Самые полезные проверки для Windows

1. Реальный A650 chipid/revision → выбранный profile, firmware names/content, APRIV/preemption/GMEM/caps.
2. A650 GMU address model и parser loaded payload/metadata → allocator/mapping/cache policy. Это самостоятельная разница с A640 и ранее уже была источником ошибки FWT1.
3. RSCC/PDC resource ownership/ucode, FAL10, GENERAL_7 и COLD_BOOT/reset ordering → затем HFI version/queue protocol. Эти параметры не должен выбирать ложный донорский family selector.
4. UCHE range conditional, APRIV/MMU switch/preemption records → отдельная проверка render/SMMU. Последующие black-screen/reset цепочки не сводить автоматически к HFI.

**Отдельно от Android:** сохранённые Windows H показывают `family=0x71,model=0x5002b2`, а qcdx ветвится по этим внутренним selectors (`../retention-review/REPORT.md`). Это не KGSL `ADRENO_REV_A650` и не функция `adreno_is_a650_family`; сам факт выбора Windows ветки не доказывает весь набор A650 capabilities. Комментарий в `adreno.h` упоминает A660/A690 как похожую register family, но фактический helper в этой версии возвращает только A650/A620. Переносить комментарий как поддержку A690 в этом дереве нельзя.

Никаких новых device reads, прошивок, патчей или подписи в этой работе не было.
