#!/bin/sh
set -eu
TOOLS=/mnt/c/elish-pc/work/tasks/esp-fat-check-20261108/tools
mkdir -p "$TOOLS"
cd "$TOOLS"
apt download dosfstools
for PACKAGE in dosfstools_*.deb; do
    dpkg-deb -x "$PACKAGE" extracted
    sha256sum "$PACKAGE"
done
./extracted/usr/sbin/fsck.fat --help
