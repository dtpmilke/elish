# Анализ куста SYSTEM (hive-20261108-fix2), read-only hivexsh, 2026-11-08

ФАКТ: 17 служб с подключом StartOverride, у всех Start=0 и "0"=dword:00000003:
atapi, EhStorTcgDrv, intelide, nvdimm, nvmedisk, pci, pciide, pmem,
qcgpio_i, QcTrEE_i, scmbus, storahci, stornvme, storvsc, TPM, vmbus, vpci

ФАКТ новые vs инцидент bsod109 (6): atapi, EhStorTcgDrv, nvdimm, nvmedisk, vmbus, vpci
ФАКТ повторно (11): intelide, pci, pciide, pmem, qcgpio_i, QcTrEE_i, scmbus,
storahci, stornvme, storvsc, TPM

ФАКТ Wi-Fi/тач:
- qcgpio_i  Start=0 SO=3  <- СЛОМАН (GPIO, зависимость тача)
- QcTrEE_i  Start=0 SO=3  <- СЛОМАН (TrEE, зависимость Wi-Fi/fw)
- qcgpio Start=0, QcTrEE Start=0, qcscm Start=0, qcspmi Start=0, qcpmic Start=0 — без StartOverride (ОК)
- qcwlan Start=3 (demand), qci2c/qci2c_i/hidi2c/nvtbb/elishnt Start=3 — без StartOverride (ОК)
- nvtbbchk Start=4 (disabled) — без SO
- athw10x в кусте отсутствует

ФАКТ: ControlSet001\Control\StartOverride НЕ существует.
ФАКТ: Select: Current=1 Default=1 Failed=0 LastKnownGood=1.

Правка (НЕ выполнять здесь): всем 17 выставить "0"=dword:00000000.
См. fix-so-proposed.txt (скрипт hivexsh -w, применять к копии SYSTEM.edit).
