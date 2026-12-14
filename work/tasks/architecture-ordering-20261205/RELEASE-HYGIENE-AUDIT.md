# Offline release-slice hygiene audit

Дата: 2026-12-05

## Scope

Проверен только `release/`. Каталог `secrets/` не открывался. Бинарные и
прошивочные форматы (`.sys`, `.dll`, `.exe`, `.cat`, `.bin`, `.img`, `.efi`,
`.zip`, `.7z`, `.cab`, `.pdb`) исключены из текстового поиска.

[redacted]
[redacted]
`BatterySerialNumber` в `release/drivers/elishbat/elishbat.c:529`, без значения,
поэтому это идентификатор API, а не утечка серийного номера.

Проверка имён файлов по `release/` не нашла `secret`, `credential`, `token`,
[redacted]

## Результат

Текущий офлайн-срез: `PASS` по заданным эвристикам. Это не заменяет ручной
review перед публикацией и не утверждает безопасность бинарных артефактов.
Машинная проверка: `audit-release-hygiene.ps1`.
