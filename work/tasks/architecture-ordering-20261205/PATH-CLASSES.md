# Registry path classes

`SOURCE-REGISTRY.json` теперь содержит `classPolicy` версии 1. Класс выводится
из физического prefix пути, а роль записи ограничивается допустимыми классами.
Проверка выполняется `verify-source-registry.ps1` до проверки существования и
equivalence.

| Класс | Prefix | Назначение |
|---|---|---|
| `source` | `data/share/`, `data/xe/` | исходники, reference tree, package source |
| `experiment` | `work/dev/`, `work/releases/` | итерации, кандидаты и промежуточные outputs |
| `evidence` | `work/tasks/` | карты, отчёты, handoff и offline gates |
| `release` | `release/` | публичный/release-срез |
| `vendor` | `data/share/drv/`, `data/share/vendor/`, `data/xe/vendor/` | внешние reference/vendor inputs |
| `tool` | `tools/` | общие инструменты |
| `backup` | `backup/`, `secrets/` | сохранённые/чувствительные зоны; в registry запрещены отдельным gate |

Такой policy намеренно проверяет только registry boundary, а не пытается
переименовать весь старый workspace за один ход. Новая запись без известного
prefix, либо роль вроде `release` под `work/dev`, ломает verifier. Роли `source`,
`build`, `candidate-source`, `package-source`, `offline-test` и остальные
разрешены только в классах, перечисленных в policy.
