#!/bin/bash
# Пока сборка падает на "'X.h' file not found", ищет X.h без учёта регистра в каталогах WDK/SDK и создаёт симлинк.
cd "$(dirname "$0")"
for i in $(seq 1 60); do
  miss=$(./build.sh 2>&1 | grep -o "fatal error: '[^']*' file not found" | head -1 | sed "s/fatal error: '\(.*\)' file not found/\1/")
  [ -z "$miss" ] && { echo "no missing headers"; exit 0; }
  base=$(basename "$miss")
  W=~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c/Include
  W2=~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c/Include/10.0.28000.0/km/crt
  S=~/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c/Include
  hit=$(find $S/10.0.28000.0/um $S/10.0.28000.0/shared $W2 -maxdepth 1 -iname "$base" -type f 2>/dev/null | head -1)
  [ -z "$hit" ] && { echo "not found anywhere: $miss"; exit 1; }
  ln -sf "$(basename "$hit")" "$(dirname "$hit")/$base" && echo "link $base -> $hit"
done
