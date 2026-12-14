# Локальная BCD — подготовлена и независимо принята (PASS)

Допуск: пользователь разрешил только локальную копию и проверку, без планшета/ESP/SYSTEM/StartOverride. Выполнен UAC RunAs powershell, exit=0. prepare-result.json success=true; enum-before.txt и enum-after.txt штатного bcdedit успешны; set-bootsequence.txt содержит результат штатной команды.

Артефакт: C:/elish-pc/work/tasks/bcd-local-fix-20261108/BCD.fixed
SHA256: 8ab37b34a5cff112f5b48b090d829c67486ff1da92a57b83c28f2623049d6c30
Исходник: C:/elish-pc/work/runs/hive-20261108-afterboot/BCD.before-bootseq
SHA256: 68c0e218fa7f6c3ca98d3363702ccb11da68c0bdb48fbda033ccee8f0d842840
Прежняя ошибочная C:/elish-pc/work/runs/hive-20261108-afterboot/BCD
SHA256: ef029b6e01c1c282bdbfc4ff52eda0f471731ffcb8450c75724577d7a2c4e460
Хеши исходников неизменны.

Факты проверки координатора (verify.py, exit=0; verification.json):
- Исходный дефект REG_SZ воспроизведён.
- В fixed bootmgr/24000002/Element тип 7 REG_MULTI_SZ; UTF-16 GUID {69680f4d-d8d9-11f1-a795-000000005aad} и два завершающих NUL.
- Полный diff значений hive содержит ДВА отличия: BootSequence и Description/KeyName BCD00000000 -> BCD00000001, возникшее при штатной обработке store. Это служебное имя, не BCD Element. Не скрываем его и не утверждаем единственность полного registry diff.
- Среди Objects изменён только BootSequence; все device/debug/policy/default/displayorder элементы сохранены.
- В штатном enum выбрана Windows 11 (kd), debug Yes. device/osdevice unknown на этом ПК не подтверждает неправильность указателей разделов планшета; их не правили.
- Первоначальный строгий тест полного diff==1 упал на Description/KeyName; уточнён до точного allowlist этих двух конкретных значений и их байтов, broad-ignore не используется. Исходники/артефакт при этом не переписывались.

Независимая RO-проверка deleg_e950b19b: PASS, review/RESULT.md, свой review/check.py подтвердил хеши, тип/байты и оба точных различия. Координатор повторно выполнил verify.py: exit=0. Замечание review о старом assert diff==1 устарело: тест уже уточнён и реально проходит с точными двумя путями/значениями. Локальный артефакт принят; это НЕ допуск к деплою и НЕ доказательство загрузки Windows.
Откат локального опыта: не использовать BCD.fixed; исходники сохранены. Перед будущим отдельно разрешённым деплоем нужны свежая резервная ESP BCD, сравнение исходного состояния, проверенный путь отката и подготовленный KD. Текущий допуск их не покрывает.
