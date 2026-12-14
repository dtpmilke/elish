# RET1 — Adreno 650 v3 retention, 18.11.2026

Контрольный прогон не устранил HFI timeout. Ранний GPU start прошёл, пользователь сообщил рабочий стол Windows. Это подтверждает изображение в прогоне, но не стабильность GPU и не отсутствие последующих проблем.

База p1x, неизменённые UEFI e3a1ea06, GMU firmware и preset-fwt3. Candidate signed SHA1 15126214522C035B7BA9B92EEED19BCB45112DF9; три слова меняют адрес GENERAL_7 и политику сохранения 1, см. RUN-RET1.md и retention-review/ARTIFACT-REVIEW.md. На планшете SWITCH_OK / Authenticode Valid / Start4 / flush; backup qcdxkm8250-ret1-78d3c3bcedb7449d93cdb749ca286912.sys.

Наша ревизия: свежие Android sysfs Adreno650v3 и SoC revision2.1, архивный DT chip06050002. KGSL ANY profile называется a650v2 и покрывает patch2; ранний patch0 не является нашей конфигурацией. См. GPU-640-650-SIDE-BY-SIDE.md.

## Наблюдение

- ARM Start3/flush и BCD_SEQUENCE_VERIFIED, reboot14:58:26; Android boot_completed1; temporary boot14:59:18.
- Исправленный isolated KD initial-prep впервые полностью прошёл live: ready_no_go, 28 accepted / 0 rejected, initial nonce/stop proof без ручного recovery. Отчёт work/runs/ret1-20261118-prep.json.
- QCDX-ENTRY, H-OBS, VOTE-D, POLL-OK; затем первый trapped HFI-TMO-STOP. Сняты семь blobs, проверены размеры, bc12/bc14 и отдельный g. Capture завершён15:04:56. Это не первый timeout: счётчик при capture уже4, start_counter3.
- Q0 read1fc/write200: один непрочитанный пакет seq41 / id1e / words 0410041e,1,5,ff. Q1 read=write=f4; Q2 read=write=0. Request flag1/seq41/reply0. Подробности ret1-snapshot.json.
- До capture не зафиксирован SMMU trap. Это не доказательство исправления SMMU: первым наблюдаемым событием в этом прогоне был HFI.
- Пользователь сообщил «Рабочий стол Windows» в ответ на вопрос об экране этого прогона.
- END: CANCEL Start4 / FLUSH ok / StartOverride absent15:05:38; чистая перезагрузка назначена. Android boot_completed1 подтверждён, начата служебная загрузка для строгого возврата p1x.

## Вывод и границы

Трёхсловная retention-policy правка недостаточна для устранения наблюдаемого HFI timeout. Нельзя по этому прогону заключить, что GENERAL_7 не важен, что все coldboot paths выполнены, либо что причина — потерянный IRQ: runtime MMIO readback не снимался, start gate остался, журнал FWT4 в кандидат не включён. Показатели разных контрольных запусков нельзя ранжировать по числу timeout без одинакового workload и момента capture.

Исходные blobs и KD transcript: work/runs/ret1-20261118-*. Дальнейшее состояние rollback записать после фактической проверки; не считать candidate принятой базой.

## Завершение
Служебная загрузка BOOT_SENT15:06:29. Rollback подтверждён SWITCH_OK Mode=Rollback SHA1=1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931 Valid START=4 FLUSH=ok; backup экспериментального файла qcdxkm8250-ret1-71565a2afb1c4ad2b12c8209b43ad536.sys. Чистый Android после возврата подтверждён ANDROID_BOOT_COMPLETED=1. Экспериментальный драйвер не принят, активная база на диске p1x. Пользователь подтвердил рабочий стол Windows во время RET1. Первое trapped событие HFI, counter4/start3, Q0 seq41 id1e payload1/5/ff, Q1/Q2 пусты. Это не первый аппаратный timeout по counter и не доказательство отсутствия более раннего render fault вне ловушки. Политика retention сама по себе HFI не устранила.

