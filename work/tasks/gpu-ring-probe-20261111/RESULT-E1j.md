# E1j — E1i без DisableVideo (контроль), 2026-11-12 00:25–00:45

ESP 80771aad… → bc13937d… (esp-live/fixed-1112-0025; запись по команде пользователя), ESP_WRITE_VERIFIED. Пресет preset-e1j.kd (= E1i). DxKMD\VIDEO пуст, Start=4. gpu-arm 00:38:03.
Сырые: e1j/kd-arm.log (точки + !analyze), e1j/ringdump.txt (!errrec + три кольца dd), e1j/rings.txt (decode_dd.py, база fffff8032e000000).

## Факты
1. [DDI-ADD] → [DDI-START] → [PATCH] (обе правки встали) → [IDLE-RET] w0=1 → **[SA-DDI-RET] w0=00000000 — StartDevice qcdx УСПЕШЕН впервые.**
2. Сразу BSOD 0x124 (Arg1 0x12, SEI, WHEA ffffb08db7bf2038, секция ARM неизвестного формата). Стек: SError принят на dxgkrnl!DpiFdoStartAdapter+0x900 (граница исключения нашей точки) — плохой доступ раньше, асинхронно.
3. Кольца: GMU-путь как в E1d (2b558c 1183 → 446 65a001 → 15bd), без 497/c88/e91 из E1i. Затем 2d89a0 ID129 (L0), 289578 ID164, 287bfc/287c64 ID17b/19d args e00a8100 (L1) — последние перед падением.

## Вывод
- DisableVideo=1 (реестр) ломает старт GMU (E1i: HFI без ответа) — механизм не установлен (возможно, меняет HFI/полосы). Контроль без него — GMU работает. Гипотеза «жёсткие сбросы испортили железо» отвергнута.
- Остаётся асинхронный SError — по аналогии с E1f видео-блок 3 (VIDC 0xAA00000). E1k: гасить только блок 3 в памяти ([блок+0x630]=0 на 0x29c604 при w20==3), конфигурацию не трогать.

## Состояние
Цель в target_fatal (после 0x124). Выход — .reboot из kd (нужен -AllowDanger) или ручной сброс. Start=4, DxKMD\VIDEO пуст.
