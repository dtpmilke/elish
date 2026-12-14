#!/usr/bin/env bash
# kd-status.sh: краткий статус kd-harness (обёртка над tools/kd/kd-status.ps1)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(cygpath -w "$ROOT/tools/kd/kd-status.ps1")" "$@"
