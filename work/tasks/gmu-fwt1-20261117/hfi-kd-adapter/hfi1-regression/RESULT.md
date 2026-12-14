# HFI1: локальное исправление host-обвязки

18.11.2026. Устройство и живая C:/kd не опрашивались; debugger/sender/runtime_probe не запускались. Использованы только архив work/runs/hfi1, временные файлы и локальный Windows PowerShell для Get-FileHash архивного файла.

## Исправлено

- PowerShellSender запускает Windows PowerShell по абсолютному системному пути и задаёт PSModulePath только дочернему процессу: штатные модули Windows PowerShell. Ошибка процесса теперь сохраняет exit code и stderr вместо неинформативного JSON parse error.
- .load преобразует обратные слеши пути в прямые; объект DLL и его SHA256 не меняются. Кавычки, CR/LF, NUL и разделитель команд отвергаются.
- Общий разбор строк снимает только начальные повторные `kd>` / `7: kd>`; ACK, HFI_BRIDGE_JSON и hit marker затем проверяются целиком. Эхо `.echo`, `>>>`, произвольные префиксы/суффиксы, неверный nonce, дубликаты и несоответствия sender envelope не становятся доказательством.

## Проверено

59 тестов адаптера +21 capture/transport +8 генератора: PASS. Полные результаты и validation.json рядом. Из них test_hfi1_recorded использует сохранённый реальный sender JSON final-breakpoints.json и точный byte interval kd-final.log. Проверки generation/creation/offset выполняются на отдельной временной копии с перебазированными курсорами. Мутации ACK/envelope отвергаются.

Двойной prompt из успешного .load повторно обработан через bootstrap с сохранёнными probe snapshots и injected sender. **Sender envelope этого .load реконструирован**, поскольку отказавший bootstrap не сохранил его; сырая строка ACK подлинная. Нельзя считать это полным воспроизведением исходного транспорта. Нативных install/hit/clear ответов в HFI1 нет: префиксы JSON/hit проверены на injected данных, аппаратная установка/попадание не подтверждены.

Реальный локальный Windows PowerShell с намеренно испорченным унаследованным PSModulePath успешно вычислил SHA256 kd-final.log; родительское окружение не изменилось. Старые31 файла evidence-manifest HFI1 проверены и не изменены. DLL неизменна: 9ba65d6376927c99c8df47fffa0fd38fabcaec3dd2f4da4c9dcbb0bd752f2851. Native build/tests не повторялись: C++ и DLL не менялись.

Исходный host_adapter.py и старый MANIFEST сохранены рядом; diff — host-adapter.diff. Новый MANIFEST фиксирует исправленный пакет. Это локальная проверка после HFI1, не новое независимое ревью и не аппаратный допуск.
