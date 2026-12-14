# Попытка установки 13 декабря

На Android ELISH_SERIAL elish проверены SHA256, заряд 82%, volume.log и install.log. До записи исходный SYS имел SHA256 F7A67612EF4EBF45CA0EB9F056335AFBFB909DA1EA263E9472D53A7330A2003E. Флаги NTFS нулевые, но при rw,norecover драйвер NTFS отказал из-за кэша Windows. Сообщения stderr из терминала не попали в install.log, ключевые строки приведены ниже.

The disk contains an unclean file system (0, 0).
Metadata kept in Windows cache, refused to mount.
Falling back to read-only mount because the NTFS partition is in an unsafe state.

Вызов write_sys для Windows не выполнялся. Строки dd до первого монтирования относятся к тесту в tmpfs. Завершение UNMOUNTED. Планшет оставлен в Android по решению пользователя, повторная запись и перезагрузка не разрешены. В будущем сначала полностью завершить работу Windows. Не применять force, восстановление журнала или удаление hiberfil. Проверка volume.sh не заменяет проверку самого драйвера NTFS. При новой попытке нужны новая сверка и разрешение. Запись неатомарна. См. SPEC.md, write.log, check-swap.log.
