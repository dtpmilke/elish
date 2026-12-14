# План настройки Windows-ПК для проекта elish

Выполнять по фазам, по порядку. После каждой фазы — запись в `docs/SETUP-LOG.md` (дата, что сделано, что не вышло).
Если шаг требует действий пользователя (UAC, перезагрузка ПК, кабель, кнопки планшета) — коротко попросить и ждать.
`ROOT` = корень комплекта на SSD (буква диска любая, определить по расположению этого файла), `C:\elish-pc` — рабочая копия.

Окружение Claude Code на Windows: инструмент Bash = **Git Bash** (bash, ssh, base64, iconv, timeout, sha1sum есть; zsh, nc — нет).
Поэтому zsh-скрипты переносим **в bash для Git Bash** (минимум правок), а то, что живёт в Windows (kd, задачи) — в PowerShell.

---

## Фаза 0. Перенос с SSD на диск ПК

1. `robocopy ROOT C:\elish-pc /E /XF ._* .DS_Store /R:1 /W:1` (файлы `._*` — мусор macOS, не копировать).
2. Сверить объём (`du -sh` по `data/*`), выборочно sha1 ключевых файлов из `data/xe/elish-gpu/STEP0_REPORT.md` (раздел 1).
3. `secrets/` → `C:\elish-pc\secrets`, права только текущему пользователю:
   `icacls C:\elish-pc\secrets /inheritance:r /grant:r "%USERNAME%:(OI)(CI)F"`.
   SSH: скопировать `elish_ed25519` в `%USERPROFILE%\.ssh\`, добавить `known_hosts.elish` в `%USERPROFILE%\.ssh\known_hosts`
   (ssh Windows требует, чтобы ключ был доступен только владельцу — те же icacls).
4. **До извлечения SSD**: достать `C:\kd` из диска старой ВМ WinDbg — `<буква JL>:\WinDbg.utm\Data\264A1500-….qcow2`
   (33 ГБ, qcow2 → GPT → NTFS). 7-Zip умеет: `7z l` по слоям (qcow2 → `*.img`/разделы → NTFS) или Arsenal/qemu-img
   (`qemu-img convert -O vhdx` + `Mount-DiskImage`). Нужно: весь каталог `\kd\` (kdwrap.ps1, *.kd, out.log не нужен) и
   параметры задачи `kd` (в `\Windows\System32\Tasks\kd` — XML, там командная строка kd.exe с ключом KDNET и портом).
   Положить в `C:\elish-pc\data\kd\`. Если не вышло — ключ KDNET есть на планшете: `bcdedit /dbgsettings` (через SSH),
   kdwrap переписать заново по описанию в `data/xe/elish-ssh/kdcmd.sh` (in.txt → kd stdin, вывод в out.log).
5. Сказать пользователю, что SSD можно извлечь (греется). Дампы разделов (`JL:\elish-port\dump`) остаются на SSD — при
   необходимости подключить снова.

## Фаза 1. Инструменты на ПК (winget, админ)

Ставить `winget install -e --id <ID> --accept-package-agreements --accept-source-agreements`. ID перед установкой проверить
`winget search` (могут отличаться). Документацию к инструментам брать через Context7.

| Что | Зачем | Примерный ID / источник |
|---|---|---|
| Git for Windows | уже есть (Claude Code) | Git.Git |
| Python 3.12 + `pip install capstone pyusb pyelftools` | патчеры, разбор, elink/kdeem | Python.Python.3.12 |
| Android platform-tools | adb, fastboot | Google.PlatformTools |
| Windows SDK + **Debugging Tools for Windows** | kd.exe, signtool, symchk | Microsoft.WindowsSDK.10.0.26100 (фича `OptionId.WindowsDesktopDebuggers`) или WinDbg (Microsoft.WinDbg) — проверить, что есть `kd.exe` |
| 7-Zip | qcow2/NTFS, архивы | 7zip.7zip |
| LLVM (по желанию) | clang-cl/lld-link нативно | LLVM.LLVM |
| ACPICA iasl | `iasl -d`, сборка SSDT | acpica.org/downloads (Windows binaries) |
| Ghidra + JDK 21 (по желанию) | проект `data/xe/elish-gpu/work/ghidra/gpu` | NationalSecurityAgency.Ghidra / EclipseAdoptium.Temurin.21.JDK |
| Zadig | WinUSB для elink (1209:0001), если понадобится | zadig.akeo.ie |
| WSL2 + Ubuntu 24.04 | сборка (повтор lima-ВМ) | `wsl --install -d Ubuntu-24.04` — **может потребовать перезагрузку ПК, спросить пользователя** |

## Фаза 2. Сборочная среда в WSL2 (повторяет lima-ВМ `mu`)

Сборка шла в Ubuntu aarch64 (lima). В WSL2 x64 те же скрипты работают (clang кросс-компилирует под aarch64-pc-windows-msvc).

1. `sudo apt install -y clang lld llvm osslsigncode python3-venv python3-capstone device-tree-compiler acpica-tools
   libhivex-bin git git-lfs build-essential uuid-dev nasm mono-devel` (последние — для Mu/EDK2, сверить с `Building.md` Mu-Silicium).
2. WDK/SDK: распаковать `/mnt/c/elish-pc/data/share/winsdk/*.nupkg` (это zip) в `~/winsdk/<имя-без-.nupkg>/` — пути
   ожидают `build.sh` (`~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c/...`).
3. Сертификат: `cp -r /mnt/c/elish-pc/secrets/nvtbb-cert2 ~/` (`chmod 600 ~/nvtbb-cert2/leaf.key`).
4. Домашний каталог старой ВМ: `tar xzf /mnt/c/elish-pc/data/vm-home/vmhome.tgz -C ~/` (elishepss-src, elishipcc, cs35probe, …).
5. `ln -s /mnt/c/elish-pc/data/share ~/share` — в старых заметках `share/...` = эта папка.
6. **Проверка**: собрать `share/src/nvtbb/build.sh` (или elishepss) и убедиться, что получен подписанный .sys; затем
   `share/src/resign.sh` на любом .sys из kona. Сравнить с ранее собранным (sha1 может отличаться из-за подписи/времени —
   сравнивать без подписи или просто убедиться, что osslsigncode verify проходит цепочку).
7. Mu-Silicium (UEFI-образы):
   - `git clone --recursive https://github.com/Project-Silicium/Mu-Silicium ~/Mu-Silicium && git -C ~/Mu-Silicium checkout
     4bd8ae83bf37de41777f19e0777db70f59383a6d && git -C ~/Mu-Silicium submodule update --init --recursive`;
   - `tar xzf /mnt/c/elish-pc/data/vm-home/mu-elish-overlay.tgz -C ~/Mu-Silicium`;
   - `git -C ~/Mu-Silicium/Mu_Basecore apply /mnt/c/elish-pc/data/vm-home/Mu_Basecore.diff`;
   - зависимости по `Building.md`, затем `python3 build_uefi.py -d elish`;
   - **проверка воспроизводимости**: собрать v8d и сравнить с `data/xe/elish-boot/Mu-elish-v8d-adsp-ipcc.img`
     (на Mac был лог `build-elish-v8d-repro.log` в vmhome.tgz — как собирались варианты v8g/v8g-gpuoff/v8g-nommu, смотреть там
     и в `data/xe/elish-gpu/STEP0_REPORT.md`). Какие AML/SSDT куда класть — `Silicium-ACPI/Platforms/Xiaomi/elish/AcpiTables.inf`.

## Фаза 3. Связь с планшетом: adb/fastboot

1. Попросить пользователя подключить планшет к ПК (USB-C) — Android загружен.
2. `adb devices` → `ELISH_SERIAL`. Если «unauthorized» — пользователь подтверждает на планшете.
3. `adb -s ELISH_SERIAL reboot bootloader` → `fastboot devices`. Если Windows не видит fastboot-устройство — драйвер
   «Android Bootloader Interface» (Google USB Driver, ставится вручную через Диспетчер устройств на VID 18D1).
   `fastboot reboot` обратно, пока ничего не грузить.

## Фаза 4. Отладчик kd на ПК (вместо UTM-ВМ + kdeem.py)

На Mac было: планшет KDNET-over-USB-EEM (USB 045E:064D) → `kdeem.py` (libusb) → UDP → kd.exe в ВМ (192.0.2.1).
На Windows-хосте должен сработать **штатный путь Microsoft**: Windows сама ставит на 045E:064D драйвер `usbnet.sys`
(«KDNET USB-EEM Network Adapter»), и kd.exe работает с ним напрямую. Проверить по документации Microsoft
(«Setting up KDNET over USB EEM», через Context7/WebFetch).

1. Параметры: dbgsettings на планшете `net hostip:169.254.255.255 port:50005 key:<ключ>` (ключ — из data/kd или
   `bcdedit /dbgsettings` по SSH). Транспорт на планшете — USB EEM (настроено ранее, см. журнал п.10 и kdeem.py).
2. Когда Windows планшета грузится с debug on — на ПК должен появиться адаптер KDNET EEM. Запуск:
   `kd.exe -k net:port=50005,key=<ключ>` (+ `-y srv*C:\symbols*https://msdl.microsoft.com/download/symbols`).
3. Если адаптер не появился/не работает — запасной путь: Zadig → WinUSB на 045E:064D и `kdeem.py 127.0.0.1` (поправить
   `sock.bind(('192.0.2.1', 0))` на `127.0.0.1`), kd с `-k net:port=50005,key=…,target=…` — по ситуации.
4. Обёртка: восстановить `C:\kd\kdwrap.ps1` + задачу планировщика `kd` (как было в ВМ: kd читает команды из `C:\kd\in.txt`,
   пишет в `C:\kd\out.log`), чтобы `kdcmd`/`reboot-img` работали без изменений логики. Задача и автозапуск — **спросить
   пользователя** перед созданием.

## Фаза 5. Порт скриптов (zsh/macOS → Git Bash + PowerShell)

Сделать каталог `C:\elish-pc\tools` (bash-скрипты для Git Bash + .ps1), общий конфиг `tools/elish.env`:
```
ELISH=/c/elish-pc; XE=$ELISH/data/xe; SER=ELISH_SERIAL; KEY=$HOME/.ssh/elish_ed25519; ALIAS=192.0.2.1
IMG_DIR=$XE/elish-boot; KD_DIR=/c/kd; LAN=192.0.1
```
| Старый скрипт (`data/xe/...`) | Что сделать |
|---|---|
| `elish-ssh/t.sh`, `tps.sh` | `print -r` → `printf '%s\n'`; ssh из Windows OpenSSH (`/c/Windows/System32/OpenSSH/ssh.exe`) или Git ssh — проверить, какой видит ключ |
| `elish-ssh/ip.sh` | скан порта 22: `nc -z -G 1` → PowerShell `Test-Connection -TcpPort 22 -TimeoutSeconds 1` параллельно (`ForEach-Object -Parallel` в pwsh 7) или bash `timeout 1 bash -c "</dev/tcp/$h/22"`; кеш `~/.elish_ip` |
| `elish-ssh/vps.sh` | **не нужен** (это был PowerShell в ВМ WinDbg) — заменить локальным `powershell -NoProfile -Command` |
| `elish-ssh/kdcmd.sh` | та же логика (метки в out.log), но файлы `C:\kd\in.txt`/`out.log` локальные |
| `elish-ssh/reboot-img.sh`, `elish-boot/reboot_to.sh` | adb/fastboot нативные; `vps.sh` → локальный PowerShell; поиск IP → новый ip |
| `elish-ssh/peptry.sh`, `hangwatch.sh`, `kdtrace.sh`, `pepbisect.sh`, `bootimg.sh` | те же правки; переносить по мере надобности |
| `elish-pep/*.sh` (bootv5h, tov5h, waitssh, failmods, procwatch) | по мере надобности |
| `elish-tools/hivepatch.sh`, `elish-boot/win_attach.sh` | офлайн-правка реестра из Android (adb + hivex) — запускать в WSL2 (`adb.exe` доступен из WSL как `/mnt/c/.../adb.exe`) |
| `elish-link/elink.py`, `kdeem.py` | убрать `/opt/homebrew/lib/libusb-1.0.dylib`; на Windows — libusb backend из `pip install libusb` или WinUSB через Zadig |
| `elish-gpu/tools/pep_boot_check.py`, генераторы | `/usr/bin/python3` → `python` (нужен capstone); `python -I` для разбора чужих файлов |
| `elish-tools/mkrepo.py` | пути `~/Documents/xe`, `/Volumes/elishbuild/share` → из env |
| `*/build.sh`, `share/src/resign.sh`, `elish-audio/inf/*.sh` | без изменений — запускать в WSL2 |

`.gitattributes` в репозитории: `*.sh eol=lf`, `*.ps1 eol=crlf` (скрипты уходят на планшет через base64 — CRLF ломает bash).

## Фаза 6. Первая загрузка Windows планшета с ПК (проверка всей цепочки)

1. Спросить пользователя, можно ли перезагружать планшет. Планшет в Android → `adb -s ELISH_SERIAL reboot bootloader` →
   `fastboot boot C:\elish-pc\data\xe\elish-boot\Mu-elish-v8d-adsp-ipcc.img` (текущая база; qcpep этап c уже стоит).
2. Если включён debug — kd должен ждать заранее (фаза 4), после остановки отпустить: `bc *; sxd ld; g`.
3. Найти IP (новый ip-скрипт), `tps`: `hostname; Get-PnpDevice -PresentOnly | ? Status -ne OK`.
4. Проверить: звук (endpoint «Динамики elish»), Wi-Fi, SSH; `bcdedit /dbgsettings` — сохранить ключ в `data/kd`.
5. `reboot-img` в тот же образ — проверить полный цикл без участия пользователя.

## Фаза 7. Контроль (doctor) и фиксация

Написать `tools/doctor.ps1` (или .sh), который выводит OK/FAIL по пунктам:
adb видит ELISH_SERIAL · fastboot (если в бутлоадере) · ssh `hostname` · kd отвечает (`kdcmd 'lm'` при живой сессии) ·
python + capstone · WSL: clang, osslsigncode, ~/winsdk, ~/nvtbb-cert2 · sha1 ключевых артефактов (STEP0_REPORT, разд. 1 и 8.3) ·
`python -I data/xe/elish-gpu/tools/pep_boot_check.py` на этапе c = OK.

Затем:
1. Обновить git-репозиторий `data/xe/elish-windows` до актуального состояния: прогнать `mkrepo.py` (с новыми путями),
   добавить GPU-хвост (elish-gpu: PLAN, STEP0_REPORT, tools, deploy, pep/stages, acpi/v8d-gpu/*.asl; .sys/.aml — в blobs
   + MANIFEST.sha256), новые скрипты `tools/`, `.gitattributes`; закоммитить локально (не пушить).
2. Создать свою память Claude на ПК: коротко «проект elish — читать C:\elish-pc\CLAUDE.md и docs/memory/…».
3. Доложить пользователю итог (что работает, что нет) и перейти к `docs/GPU-NEXT.md` — **только после подтверждения**.
