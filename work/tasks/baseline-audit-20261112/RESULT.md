# Аудит базы: устройства в Error (2026-11-12, Windows под kd, GPU не взведён)
Данные: error-devices.txt (52 из 438 PnP-устройств; группировка group.py), 42 ACPI-устройства в OK.
## Факты
- Основной PEP ACPI\QCOM2519 — Status OK, служба qcpep RUNNING. В OK также: SCM, SPMI, GPIO, Data IPC Router, I2C, PIL (251B), Aqstic, Subsystem Dependency, PMIC, PMIC GPIO, Reset Power Error Notifier, TrEE, Protection Domain Registry, USB Type-C, TFTP, SMP2P-порт (258D), IOMMU (259B x2), UFS и др.
- Error: ~40 ACPI-HID код 28 (нет драйвера): BAM (250A x8), ADC (2512), diag/модем/crashdump/qdss/LTE coex и т.п., AMSS_Child00/01 (ADSP slimbus/subsys), SoC partition, syscache (258C), PMIC ext (25CE), qcabd (2527), аудио/LED/GNSS/камера. Драйверы есть в паке data/share/drv/kona, на планшете не установлены.
- 7 «System Manager Device» (254C/254E/2550/255C x2/255D x2/255E) = ThermalZone (TSENS) в DSDT, qcpep привязан ко всем TSENS-HID, второй/следующие экземпляры c0000034; в qcpep8250.sys нет строк для причины. Документ docs/AUDIT-2026-11-03.md:8: «термо-мониторинг, на питание не влияет».
## Вывод
Ни одно устройство в Error не похоже на блокер PoFx GPU [отчёт разведчика + мои проверки OK-списка]. Основной стек платформы (PEP, SCM, SPMI, GPIO, PIL, PMIC, IOMMU, UFS) поднят. База GPU-блокеров в списке Error не выявлена: стены №1/№5/№3 — в самом qcdx и его интеграции с PoFx/PEP.
Остаётся не проверено: SOID=0 против истинного soc_id (читать из Android /sys/devices/soc0/soc_id), TZ7(QCOM2550)->GPU0.AVS0, _DEP GPU0.
