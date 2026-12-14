# chg-ctl: управление зарядкой SMB5 (5 В) — отчёт

**Задача:** добавить в elishbat (база chg-probe3) блок управления обычной зарядкой 5 В через SPMI-запись (EXT_WRITEL).
**Сборка:** `out/elishbat-chgctl.unsigned.sys` (ARM64, WDM, battery miniclass).
**sha1:** `3972be1daaaa93da6c6f269a9d4d547f29d95a09` (15872 байт)
**build.log sha1:** `a3db0e0ab63b84908691b325b8f42b73b4c22bf4`

---

## 1. Что изменено (diff chg-probe3 → chg-ctl)

Полный diff: `diffs/elishbat.c.diff` (356 строк). Кратко:

| Файл:строка (chg-ctl) | Что | Зачем |
|---|---|---|
| `elishbat.c:21-22` | `SPMI_CHNLS 0x0C600000`, `SPMI_CHNLS_SZ 0x2000000` | RW-канал SPMI для записей |
| `elishbat.c:26-39` | `#define REG_*` для SMB5-регистров, `CHG_ERR_*`, `TEMP_*` | Адреса и пороги |
| `elishbat.c:59-60` | `SpChnls`, `ApidMisc` в EXT | Маппинг RW-канала, APID MISC |
| `elishbat.c:76-88` | `ChgCtl`, `ChgIclMax`, `ChgIclForce`, `ChgTempCtl`, `ChgCtlErr/Icl/Type/State/Writes`, `TempState`, `LastPlugin`, `NeedInit` | Состояние управления |
| `elishbat.c:218-249` | `SpmiWriteSt`, `SpmiWrite` | Запись EXT_WRITEL через RW-канал |
| `elishbat.c:487-610` | `IclByType`, `SetIcl`, `WdogPet`, `TempCheck`, `SetChgEnable`, `ChgControl` | Логика управления |
| `elishbat.c:612-665` | `PollWork`: вызов `ChgControl` + `WdogPet` под замком, журнал в реестр | Интеграция в опрос |
| `elishbat.c:712` | `HwInit`: маппинг `SPMI_CHNLS`, `FindApid(0x216)` для MISC | Инициализация |
| `elishbat.c:733` | `HwFree`: `MmUnmapIoSpace(SpChnls)` | Освобождение |
| `elishbat.c:773-786` | `Start`: чтение ключей `ChgCtl`, `ChgIclMax`, `ChgIclForce`, `ChgTempCtl` | Конфигурация |
| `elishbat.c:355` | `PowerState`: убрана проверка `Mw > 0` для CHARGING | CHARGING по статусу заряда |

---

## 2. Доказательства: формат записи SPMI

### 2.1. Opcode EXT_WRITEL = 0

**ФАКТ:** `spmi-pmic-arb.c:69` — `PMIC_ARB_OP_EXT_WRITEL = 0, PMIC_ARB_OP_EXT_READL = 1` (v5).
Чтение в elishbat.c:216 кодирует `(1u << 27) | ((Addr & 0xFF) << 4)` = `(EXT_READL=1 << 27) | (addr & 0xFF) << 4 | (bc=0)`.
Запись по аналогии: `(0u << 27) | ((Addr & 0xFF) << 4)` = `((Addr & 0xFF) << 4)`.

### 2.2. Формат команды v5

**ФАКТ:** `spmi-pmic-arb.c:1028` — `pmic_arb_fmt_cmd_v2(u8 opc, u8 sid, u16 addr, u8 bc): return (opc << 27) | ((addr & 0xff) << 4) | (bc & 0x7);`
v5 использует `fmt_cmd = pmic_arb_fmt_cmd_v2` (`spmi-pmic-arb.c:1165`).
Для 1 байта: `bc = len - 1 = 0`.

### 2.3. RW-канал vs observer

**ФАКТ:** `spmi-pmic-arb.c:993-1013` — `pmic_arb_offset_v5`:
- `CHANNEL_OBS` (чтение): `offset = 0x10000 * ee + 0x80 * apid` в `rd_base` (obsrvr).
- `CHANNEL_RW` (запись): `offset = 0x10000 * apid` в `wr_base` (chnls).

**ФАКТ:** `live.dts:4111` — `reg = <0xc440000 0x1100 0xc600000 0x2000000 0xe600000 0x100000 ...>`.
`reg-names = "core chnls obsrvr intr cnfg"` → chnls = `0x0C600000`, obsrvr = `0x0E600000`.
`qcom,ee = <0x00>` → EE=0.

### 2.4. Порядок записи

**ФАКТ:** `spmi-pmic-arb.c:430-437` — `pmic_arb_write_cmd`:
1. Данные → `WDATA0` (offset `0x10`) через `pmic_arb_write_data` (`spmi-pmic-arb.c:241`).
2. Команда → `CMD` (offset `0x00`) через `pmic_arb_base_write`.
3. Ожидание `STATUS` (offset `0x08`): DONE=bit0, ошибки=bits 1-3 (`spmi-pmic-arb.c:53-57`).

Реализация `SpmiWriteSt` (`elishbat.c:232-247`): `W[4] = Val` (WDATA0), `W[0] = (Addr&0xFF)<<4` (CMD), опрос `W[2]` (STATUS).

### 2.5. Ownership RW-канала

**ФАКТ:** `spmi-pmic-arb.c:1007` — RW-канал проверяет `write_ee != ee → EPERM`. Для PM8150B SID2 owner должен совпадать с EE=0. Если ownership не совпадает — статус DENIED (bit2), наш код вернёт ошибку. **РИСК:** если ownership другой, записи не пройдут.

---

## 3. Ответы на пункты 5–8

### П.5 — Watchdog SMB5

**ФАКТ:** `WD_CFG_REG = 0x1651 = 0x62` (MISC_BASE+0x51, `smb5-reg.h:530`):
- bit6=1: `BARK_WDOG_INT_EN_BIT` (`smb5-reg.h:532`)
- bit5=1: **не определён в smb5-reg.h** — по PM8150B PMIC docs это `WDOG_TIMER_EN` (глобальный enable watchdog). Загрузчик/Android оставил его включённым.
- bit1=1: `WDOG_TIMER_EN_ON_PLUGIN_BIT` (`smb5-reg.h:533`)

**ФАКТ:** `SNARL_BARK_BITE_WD_CFG_REG = 0x1653 = 0x0C` (`smb5-reg.h:535`):
- bits 6:4=0: SNARL timeout = 62.5 мс
- bits 3:2=3: BARK timeout (ilog2(128/16)=3 → 128 мс)
- bits 1:0=0: BITE timeout = 0
- bit7=0: `BITE_WDOG_DISABLE_CHARGING_CFG_BIT = 0` — заряд НЕ отключается на bite

**ВЫВОД:** watchdog **включён** (bit5=1 + bit1=1), BARK interrupt активен (bit6=1). Таймауты короткие (SNARL 62.5 мс, BARK 128 мс). Без pet watchdog будет срабатывать каждые ~128 мс.

**РЕШЕНИЕ:** pet реализован (`WdogPet`, `elishbat.c:522-525`): запись `0x1643 = 1` каждый проход опроса при `ChgCtl=1`.
Доказательство необходимости: `smb5-lib.c:10339` — `smblib_write(chg, BARK_BITE_WDOG_PET_REG, BARK_BITE_WDOG_PET_BIT)` в `wdog_bark_irq_handler`.
Адрес `BARK_BITE_WDOG_PET_REG = MISC_BASE + 0x43 = 0x1643` (`smb5-reg.h:520`).

### П.6 — Температура

**ФАКТ (DT):** `live.dts:39835-39838` (профиль k81):
- `qcom,jeita-too-hot = <0x244>` = 580 → 58.0°C (стоп)
- `qcom,jeita-too-cold = <0xffffff9c>` = -100 → -10.0°C (стоп)
- `qcom,jeita-warm-th = <0x1e0>` = 480 → 48.0°C (warm)
- `qcom,jeita-cool-th = <0x96>` = 150 → 15.0°C (cool)

**ФАКТ:** `live.dts:4613` — `qcom,sw-jeita-enable` — программный JEITA включён.
**ФАКТ:** `qpnp-smb5.c:4235` — Linux **отключает** HW JEITA (`JEITA_EN_CFG_REG 0x1090` очищается по маске 0xFF при bq27z561).
Поэтому остаточная конфигурация 0x1090=0x1F не обеспечивает автономную температурную политику.

**ФАКТ:** температура из fuel gauge: `elishbat.c:281` — `ReadWord(B, 0x06, &N.Temp)` (bq27z561 register 0x06, дека-Кельвины). Конвертация: `TC10 = Temp - 2731` (дека-Цельсии).

**Пороги задачи vs DT:**
| Параметр | Задача | DT | Что строже |
|---|---|---|---|
| ICL limit | 43°C | 48°C (warm) | Задача (43 < 48) |
| Стоп заряда (hot) | 47°C | 58°C (too-hot) | Задача (47 < 58) |
| Стоп заряда (cold) | 2°C | -10°C (too-cold) | Задача (2 > -10) |

Задача строже по всем порогам → используются пороги задачи (43/47/2°C). Гистерезис 3°C.

**Реализация:** `TempCheck` (`elishbat.c:527-555`): T≥43°C → ICL 0x0A; T≥47°C или T<2°C → `SetChgEnable(FALSE)` + ICL 0x0A. Возврат при T<40°C (43-3) / T<44°C (47-3) / T≥5°C (2+3). Включается ключом `ChgTempCtl=1`.

### П.7 — Опрос при погашенном экране

**ФАКТ:** таймер — `KeSetTimerEx` с интервалом 15 с (`elishbat.c:832`). KTIMER работает в Modern Standby — система пробуждается для таймеров. DPC → `IoQueueWorkItem(DelayedWorkQueue)` → `PollWork`. **Нет** power-callback'ов, останавливающих таймер: `DispPower` (`elishbat.c:884-889`) только пробрасывает IRP вниз (`PoCallDriver`). Нет `IRP_MN_SET_POWER`-обработки, нет `PoRegisterSystemState`.

**ВЫВОД:** опрос продолжает работать при погашенном экране. **Исправление не требуется.** Интервал управления — 15 с (≤15 с по ТЗ).

**РИСК (ГИПОТЕЗА):** в глубоком Modern Standby (DRIPS) обработка work items может задерживаться до пробуждения. KTIMER гарантирует пробуждение, но фактический интервал может быть больше 15 с. Для watchdog pet это некритично (pet идёт в том же проходе, что и опрос).

### П.8 — Статус для Windows

**ФАКТ:** `PowerState` (`elishbat.c:355-362`) — **исправлен**: убрана проверка `Mw > 0` для `BATTERY_CHARGING`.
- `BATTERY_POWER_ON_LINE` ← `E->Online` (0x1310 bit4 = USBIN plugin)
- `BATTERY_CHARGING` ← `E->Online && E->ChgState ∈ [1..4]` (0x1006 bits2:0: TRICKLE/PRE/FULLON/TAPER)
- `BATTERY_DISCHARGING` ← `!E->Online || Mw < -50`
- `BATTERY_CRITICAL` ← `!E->Online && Rem < 3% Full`

Раньше `Mw > 0` мог скрыть CHARGING при низком токе (taper, малый SOC). Теперь — чисто по статусу.

---

## 4. Таблица ключей реестра

Все в `HKLM\SYSTEM\CurrentControlSet\Services\elishbat` (тот же ключ, что Guard/ChgDump).

| Ключ | Тип | По умолчанию | Назначение |
|---|---|---|---|
| **ChgCtl** | DWORD | **0** | 0 = только чтение (как chg-probe3). 1 = управление ICL/watchdog/температурой |
| **ChgIclMax** | DWORD | 0x1E (1500 мА) | Макс. ICL, ед. 50 мА. Жёсткий предел в коде: 0x1E |
| **ChgIclForce** | DWORD | 0 | ≠0 → принудительное значение ICL (для теста). При SDP ≤ 0x10 (800 мА) |
| **ChgTempCtl** | DWORD | 0 | 0 = выкл. 1 = температурный ограничитель |
| **ChgCtlIcl** | DWORD | — (пишется) | Последнее записанное ICL |
| **ChgCtlType** | DWORD | — (пишется) | Тип зарядника (0x1308 & 0x7F) |
| **ChgCtlState** | DWORD | — (пишется) | 0=IDLE, 1=ACTIVE, 2=ERROR, 3=TEMP_STOP |
| **ChgCtlWrites** | DWORD | — (пишется) | Счётчик записей в PMIC |
| **ChgCtlErr** | DWORD | — (пишется) | 0=нет, 1=SPMI, 2=verify fail |

Записи ChgCtlIcl/Type/State/Writes/Err — один раз за проход опроса, вне замка, без ZwFlushKey.

---

## 5. Какой ICL ставится по типу (0x1308 & 0x7F)

| Тип | Бит | ICL | Комментарий |
|---|---|---|---|
| SDP | bit0 | 0x0A (500 мА) | Стандарт USB 2.0 |
| OCP | bit1 | 0x0A | Неизвестный источник |
| CDP | bit2 | 0x1E (1500 мА) | Charging Downstream Port |
| DCP | bit3 | 0x1E | Dedicated Charging Port |
| FLOAT | bit4 | 0x0A | Плавающий |
| QC2 | bit5 | 0x1E | Quick Charge 2.0 (5 В) |
| QC3 | bit6 | 0x1E | Quick Charge 3.0 (5 В) |
| 0 / несколько | — | 0x0A | Консервативно |

Ограничение: `min(Icl, ChgIclMax)`, `ChgIclMax ≤ 0x1E` (жёстко).
При `ChgIclForce ≠ 0`: используется Force, для SDP ≤ 0x10.

---

## 6. Записи в PMIC

| Регистр | Адрес | Что пишем | Когда |
|---|---|---|---|
| USBIN_CURRENT_LIMIT_CFG | 0x1370 | ICL (ед. 50 мА) | При изменении типа/температуры |
| BARK_BITE_WDOG_PET | 0x1643 | 1 (pet) | Каждый проход при ChgCtl=1 |
| CHARGING_ENABLE_CMD | 0x1042 | 0/1 | Стоп/старт заряда (температура) |

**FCC (0x1061), FV (0x1070) НЕ трогаем.** Другие записи в PMIC отсутствуют.

---

## 7. План проверки (одна функция на загрузку)

### Шаг 0: Базовая проверка (без ключей)
1. Установить elishbat-chgctl.unsigned.sys (подписать координатору).
2. Загрузиться. **Без ключей ChgCtl** = поведение chg-probe3 (только чтение).
3. Проверить: батарея читается, статус ONLINE/DISCHARGING корректен.
4. В реестре: `ChgCtl=0`, нет ChgCtlErr.

### Шаг 1: ChgCtl=1 (управление ICL)
1. Поставить `ChgCtl=1`. Перезагрузиться.
2. **Под kd:** проверить что SPMI-запись проходит (ChgCtlWrites > 0, ChgCtlErr=0).
3. На настенном заряднике: `ChgCtlType=0x08` (DCP), `ChgCtlIcl=0x1E` (1500 мА).
4. На ПК: `ChgCtlType=0x01` (SDP), `ChgCtlIcl=0x0A` (500 мА).
5. Ток батареи положительный, энергия растёт.

### Шаг 2: ChgIclForce (тест записи под kd)
1. `ChgCtl=1`, `ChgIclForce=0x10` (800 мА). Перезагрузиться.
2. Под kd: `ChgCtlIcl=0x10` на настенном (не SDP).
3. На ПК (SDP): `ChgCtlIcl=0x10` (≤0x10 для SDP).
4. Снять ChgIclForce (0), перезагрузиться — ICL вернётся по таблице.

### Шаг 3: Watchdog pet
1. `ChgCtl=1`. Перезагрузиться **без kd**.
2. Наблюдать 5+ минут: система не зависает, заряд продолжается.
3. Если зависание — watchdog pet не работает (проверить ApidMisc).

### Шаг 4: ChgTempCtl (температура)
1. `ChgCtl=1`, `ChgTempCtl=1`. Перезагрузиться.
2. Нагреть батарею до ~43°C: `ChgCtlIcl=0x0A` (ограничение).
3. Нагреть до ~47°C: `ChgCtlState=3` (TEMP_STOP), заряд прекращён.
4. Остудить до <44°C: заряд возобновляется (гистерезис).

### Шаг 5: Статус BattC
1. Подключить кабель: Windows показывает «Зарядка».
2. Отключить: «От батареи».
3. BatteryInfoView / powercfg: PowerState корректен.

---

## 8. Риски

1. **Ownership RW-канала:** если EE=0 не является owner'ом SID2 для записи — статус DENIED, записи не пройдут. Проверить первым делом под kd (ChgCtlErr=1 означает SPMI-ошибку).
2. **BIT(5) в WD_CFG=0x62:** не определён в smb5-reg.h. ГИПОТЕЗА: WDOG_TIMER_EN (по PM8150B docs). Если неверно — pet может быть не нужен, но запись 0x1643=1 безвредна.
3. **Глубокий DRIPS:** задержка обработки work items может увеличить фактический интервал опроса. Для зарядки не критично, но watchdog pet теоретически может запоздать.
4. **HTH (Т<2°C):** порог задачи (2°C) значительно строже DT (-10°C). На морозе заряд будет запрещён раньше — это намеренно по ТЗ.
5. **Запись 0x1042 (CHG_ENABLE):** используется только для температурного стопа. При `ChgTempCtl=0` не пишется.

---

## 9. Файлы

| Путь | Содержимое |
|---|---|
| `src/elishbat.c` | Исходник (855 строк) |
| `src/build-chgctl.sh` | Скрипт сборки (WSL) |
| `src/build-chg.sh`, `src/build.sh`, `src/build-base.sh` | Унаследованы от chg-probe3 |
| `src/elishbat.c.git-*` | Референсные версии от chg-probe3 |
| `out/elishbat-chgctl.unsigned.sys` | Собранный драйвер (15872 байт) |
| `out/build.log` | Лог сборки (17 warnings, 0 errors — все из WDK-заголовков) |
| `out/elishbat-chgctl.map` | Карта символов |
| `diffs/elishbat.c.diff` | Полный diff chg-probe3 → chg-ctl (356 строк) |
