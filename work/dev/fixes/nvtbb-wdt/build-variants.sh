#!/bin/bash
# Сборка тестовых вариантов: A-atomic и B-idlepoll (флаги как у rel12: -DNVT_RELEASE). Выход: $1 (по умолчанию ~/nvtbb-wdt-out)
cd "$(dirname "$0")"; D=${1:-~/nvtbb-wdt-out}
OUT=$D/A NVT_DEFS="-DNVT_RELEASE -DNVT_FIX_ATOMIC" bash build.sh
OUT=$D/B NVT_DEFS="-DNVT_RELEASE -DNVT_FIX_IDLEPOLL" bash build.sh
