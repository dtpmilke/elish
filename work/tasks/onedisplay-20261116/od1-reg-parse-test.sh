#!/usr/bin/env bash
# od1-reg-parse-test.sh - офлайн: grep-ы od1-reg.sh на настоящих логах dxkmd-reg прошлых прогонов.

set -u
clean() { grep -a -v "post-quantum\|store now\|openssh.com" "$1" | tr -d '\r'; }
R=C:/elish-pc/work/runs
for f in $R/e1db-reg-Preemption.txt $R/e1cx-reg-Preemption-set1.txt; do
  echo "== $f"
  clean "$f" | grep -c "QCDX Start = 4" | sed 's/^/start4=/'
  clean "$f" | grep -i "^sys " | sed 's/^/sysline: /'
  echo "after-section:"; clean "$f" | sed -n '/--- DxKMD after:/,$p' | head -12
done
echo "== regex test on set1 (Preemption 0x1):"
clean $R/e1cx-reg-Preemption-set1.txt | sed -n '/--- DxKMD after:/,$p' | grep -E -c "Preemption +REG_DWORD +0x1$"
