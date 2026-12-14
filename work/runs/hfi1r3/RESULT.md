# HFI1r3, 18 ноября 2026

Один аппаратный прогон. На entry QCDX+0x1335f0 DLL с SHA256 0eb22f6fae79707fa561ebd156bb46246214a9d6391354cc8db578d58b195a36 подтвердила установку ID17 на 0xfffff8001490ec5c. Аппаратная execute, размер 4, flags 0x14, доступных слотов 2 → 1. На entry timeout_opcode=null. После продолжения в 22:35:52 и до контрольного break срабатывания не зарегистрировано. При контрольной остановке ID17 оставалась включена, timeout_opcode=0x90fff468, hit_confirmed=false.

Контроллер завершил работу с HOLD при проверке контекста очистки. Нативный ответ clear содержит ok=true, mutation=cleared и пустой after.breakpoints. Последующий независимый bl также пуст. Без попадания файлы HFI не снимались.

Start=4, FLUSH ok, отсутствие armed/override подтверждены. Перед завершением QCDX Running. Штатный shutdown 22:39:19 по Дубаю. Android boot_completed=1 подтверждён. Ответы с установки до снятия в kd-before-return.log.
