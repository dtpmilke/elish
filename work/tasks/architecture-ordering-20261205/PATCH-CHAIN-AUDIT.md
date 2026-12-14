# GPU patch chain — offline source → patcher → output audit

Дата: 2026-12-05

## Подтверждённая цепочка

```text
p1c (signed/stripped evidence)
 ├─> p1d, p1e, p1f, p1g
 └─> p1h (merge p1g + p1e)
      -> p1i -> p1j -> p1k -> p1l -> p1m -> p1n
           ├─> p1o (альтернативный base: p1n или p1m)
           ├─> p1p (экспериментальная ветка; не вход p1q)
           └─> p1q -> p1r -> p1t/p1s/p1u
                    └─> p1v (p1r + p1o)
                         -> p1w (p1r + p1t + p1v)
                              -> p1x -> p1y -> p1z
                                   -> p2a -> p2b -> p2c -> p2d -> p2e
```

`p2f`, `p2g`, `p2h`, `p2i`, `p2j` — независимые варианты поверх p2e; `p2k`
строится поверх p2j. Все перечисленные unsigned outputs присутствуют в своих
каталогах `work/dev/p*`.

## Найденная энтропия и миграция

До этого раунда пять сборщиков p2f..p2j брали одинаково названный вход из
`work/releases/gpu-p2e-stable`. Сравнение показало полное совпадение SHA-256
прошивки p2e и `build_p2e.py` с `work/dev/p2e`. Поэтому `SRC` в этих пяти
сборщиках переведён на `work/dev/p2e`; старый каталог сохранён и не удалён.

Это локальная миграция пути, не изменение патча: пять offline-сборок после
переноса сохранили прежние SHA-256 outputs:

| output | SHA-256 |
|---|---|
| p2f | `97C28C03058F9D396AB958675A33EDEA8FF51F1107825B7C90E56CD70D0AC85A` |
| p2g | `A60039C602ECB0E59EE894620403F4984EEB14660F3910727A96292D432CA28F` |
| p2h | `46804B4AF6C145936F49D7740A144AA923066631503C8AE12F9A817973D9C70C` |
| p2i | `C4E515AFEE7F9115357C2E66B7C0F64636766360EE6CA781A108508961A51136` |
| p2j | `B6ED5D8C98AEAA13D4F2D28CE4AE9CA76E04C0DC919521DBF90B757497479F93` |

## Оставшиеся границы

- p1d/p1f и apply-скрипты ссылаются на signed/evidence контур; это не переносится
  автоматически в `data/share` или `release`.
- p1o допускает две базы, поэтому он остаётся явно ветвящимся экспериментом.
- p1x дополнительно читает вендорские/KGSL reference sources; они не являются
  заменяемыми копиями драйвера.
- `work/releases/gpu-p2e-stable` пока не удаляется: он содержит release/sign
  материалы и не был проверен как лишний для всех вызывающих сторон.

Машинный gate текущей миграции: `verify-patch-chain.ps1`.

После расширения gate проверяет все p1d..p1z nodes: наличие patch/build
entrypoint, unsigned output, каждую линейную/merge/alternative edge и три
reference inputs p1x. Вместе с p2a..p2k и p2f..p2j это 35 явно проверяемых
edges. Gate статический и офлайн: он не подписывает, не деплоит и не обращается
к планшету.
