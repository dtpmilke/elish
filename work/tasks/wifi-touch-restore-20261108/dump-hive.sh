#!/bin/bash
# Dump service start types + root-enumerated device instances from a SYSTEM hive via hivexsh.
# usage: dump-hive.sh <hive-path>
set -u
H="$1"
{
  echo "# === SERVICES"
  for s in elishnt elishpcie elishgpu elishdod elishsleepst elishtsens elishusb elishepss elishaud elishbat elishbl elishipcc nvtbb qcgpio_i QcTrEE_i qcwlan qcgpio qctree qcpep; do
    echo "--- $s"
    printf 'cd Services\\%s\nlsval\n' "$s"
    printf 'cd Services\\%s\nlsval StartOverride\n' "$s" 2>/dev/null
  done
  echo "=== ENUM ROOT"
  printf 'cd Enum\\ROOT\nls\n'
  echo "=== ENUM PCI/ACPI markers"
  printf 'cd Enum\\PCI\nls\n'
} | hivexsh -w "$H" 2>&1
