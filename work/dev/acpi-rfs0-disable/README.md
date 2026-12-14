# Отключение `ACPI\QCOM2517` (`\_SB.RFS0`) в DSDT

В `dsdt_live.dsl` (строки 90556–90596) уже объявлены:
- `Device (RFS0)` с `_HID = "QCOM2517"` (Remote File System / RMTFS для модема, которого нет на Wi-Fi планшете `elish`).
- `Scope (\_SB.RFS0) { Method (_STA, 0, NotSerialized) { Return (0x0B) } }`.

## Почему нельзя просто добавить отдельную SSDT
Так как `_STA` уже определён в DSDT, отдельная SSDT с `Method (_STA)` вызовет коллизию `AE_ALREADY_EXISTS` / `ACPI_BIOS_ERROR`.

## Как исправить
Пропатчить `Method (_STA)` для `\_SB.RFS0` непосредственно в DSDT (`Return (0x0B)` → `Return (0x00)`), чтобы скрыть устройство из Диспетчера устройств.
