# kd harness: why commands looked "lost" (багуля)

Дата: 2026-11-09. Область: `work/ops/kd-cmd.sh`, `work/ops/kd-send-probe.ps1`,
`tools/kd/kd-send.ps1`, `tools/kd/kd-send-core.ps1`, `tools/kd/kdwrap.ps1`.
Статус: причина найдена, `kd-cmd.sh` исправлен и проверен на живом kd.

## Как устроено на самом деле (факты из кода)

- `kd-send-core.ps1:73-123` — транспорт ровно один: файл `C:\kd\in.txt`.
  Каталог `C:\kd\requests` — это только журнал (`<id>.json`, `<id>.result.json`,
  `blocked-request.json`), а НЕ очередь, которую кто-то разбирает. `kdwrap.ps1`
  читает только `in.txt` каждые 500 мс.
- `kd-send-core.ps1:108` — payload ordinary-команды это
  `<command>; .echo __KD_ACK_<32hex>_END__` одной физической строкой.
- `kd-send-core.ps1:23-47` — ACK засчитывается только если в хвосте лога есть
  отдельная строка ровно с маркером; строки `>>> ...` (эхо обёртки) отброшены.
- `kd-send-core.ps1:129-143` — успех = `in.txt` исчез (consumer забрал) И маркер
  в логе. Для `-Continue` успех = только исчезновение `in.txt`
  (`dispatched_not_completed`, никакого ACK не ждётся).
- `kd-send-core.ps1:11-20` — `g` разрешён ТОЛЬКО через `-AllowContinue`;
  в составе compound (`g; .echo ...`) он запрещён явно.
- `kd-send-core.ps1:93-95,147-155` — любой таймаут создаёт
  `blocked-request.json`, который sender сам не снимает («manual inspection only»).

## Дефекты

1. **`kd-cmd.sh 'g'` не работал вообще (главная «багуля»).**
   Обёртка всегда вызывала `kd-send.ps1 -Command "$CMD"`. Для `g` это
   `Resolve-KdSendCommand` → throw «g requires the separate -AllowContinue
   switch», процесс падал с rc≠0, а `>/dev/null 2>&1` (`kd-cmd.sh:20` старая)
   глушил и stderr, и код возврата. Наружу выходило ложное
   `[no new log output; kd may be running the target]` — выглядело как «очередь
   теряет команды», хотя команда даже не была сформирована.
   Проверка: `printf 'g\n' > /c/kd/in.txt` исполнялся мгновенно и проба E
   сработала (`[E-OK]`, `[E-TIMEOUT]`, `[E-ROQ]`) — транспорт был живой.

2. **Ложная диагностика второго рода: timeout ≠ недоставка.**
   kd применяет ввод только когда цель на останове. Пока target running,
   `in.txt` забирается (Consumed=true), но ACK не появится никогда →
   `timeout_unknown`. Для ordinary-команд это неотличимо от потери, поэтому
   вывод обёртки «kd may be running the target» случайно был правдой по
   смыслу, но не по причине.

3. **`kd-send-probe.ps1` не продолжает цель.**
   Скрипт ставит bp и читает дампы, но `g` не отправляет (`kd-send-probe.ps1:12-23`).
   Проба «висит» без маркеров, пока continue не будет отправлен отдельно —
   легко принять за поломку доставки.

4. **Таймаут блокирует все последующие отправки.**
   `blocked-request.json` не снимается sender'ом намеренно; `kd-cmd.sh` снимал
   его только в начале своего запуска. Любой фоновый `kd-send.ps1` после
   таймаута молча падал с «Prior request timed out».

5. **ACK доказывает только парсинг команды.** `.echo` встаёт в конец compound,
   поэтому `state=acknowledged` возможен и при ошибке самой команды (например,
   `bp` с несуществующим адресом). Для bp/дампов нужно проверять маркеры, а не ACK.

## Что изменено

`work/ops/kd-cmd.sh`:
- `g` уходит через `-Continue`, остальное — через `-Command`;
- вывод sender'а больше не глушится: печатается `[sender rc=N state=...]`,
  при отсутствии state — хвост ошибки;
- убрано вводящее в заблуждение сообщение, теперь `[no new log output]`;
- добавлен `bash -n`-чистый разбор state из JSON.

Проверено на живом kd:
- `.lastevent` → `[sender rc=2 state=timeout_unknown]` (цель бежала — ожидаемо);
- `g` → `[sender rc=3 state=dispatched_not_completed]` (ввод доставлен; раньше
  здесь было молчаливое падение).

## Осталось

- `kd-send-probe.ps1`: добавить `-Resume` (отправка `g` после расстановки bp).
- kd-cmd.sh: отличать «target running» от «команда не разобрана» по
  `.lastevent`/`bl` до отправки, чтобы не жечь таймаут вслепую.
