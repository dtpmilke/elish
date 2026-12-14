# Portable queue/fence hardening — 2026-12-10

## Вопрос

Может ли завершение раннего fence безопасно освобождать часть A6xx ring,
не затирая более новые незавершённые submissions и не откатывая completion
устаревшим значением?

## Изменения

- `src/a6xx_hw.h`: добавлен bounded массив из 64 записей
  `A6xxSubmission(fence, word_count)` и `submission_count`.
- `src/a6xx_hw.c`: `submit` резервирует запись до публикации fence; `retire`
  освобождает завершённые submissions по порядку и корректно двигает
  `read_pos` через wrap; `fence_is_complete` не опускается ниже уже
  подтверждённого completion.
- `tests/test_a6xx_hw.c`: добавлены два outstanding submissions, partial
  retire, wrap и stale-completion regression.

## Проверка

Команды:

```text
pwsh -NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\work\tasks\gpu-wddm-from-scratch-20261206\tests\run-tests.ps1
pwsh -NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\work\tasks\gpu-wddm-from-scratch-20261206\validate-all.ps1
```

Наблюдение: обе команды завершились с кодом 0. `validate-all` сообщил
`portable tests + ARM64 and AMD64 packages`, все тесты A6xx/WDDM/GMU/HFI/IRQ
остались PASS.

## Границы

Это только offline portable core. Реальная синхронизация ISR/DPC, reset epoch,
WDDM scheduler и GPU hardware submit ещё не доказаны. Планшет, EFI, BCD,
Android, DriverStore и подпись не изменялись.
