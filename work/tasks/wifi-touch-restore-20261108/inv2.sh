#!/system/bin/sh
# READ-ONLY (v2): handle UTF-16 INFs, print names properly.
W=/mnt/winro
echo "--- encoding probe oem0/oem1"
for f in $W/Windows/INF/oem0.inf $W/Windows/INF/oem1.inf; do
  echo "$f:"; head -c 64 "$f" | od -An -c | head -4
done
echo "--- inf -> ascii provider/hwid"
for f in $W/Windows/INF/oem*.inf; do
  b=$(basename "$f")
  enc=$(head -c 2 "$f" | od -An -tx1 | tr -d ' \n')
  if [ "$enc" = "fffe" ] || [ "$enc" = "feff" ]; then
    txt() { iconv -f UTF-16LE -t UTF-8 "$1" 2>/dev/null; }
  else
    txt() { cat "$1"; }
  fi
  prov=$(txt "$f" | grep -m1 -i '^ *Provider' | cut -d= -f2- | tr -d '\r')
  hw=$(txt "$f" | grep -oiE 'NVTBB|elishnt|Novatek|qcwlan|VEN_17CB' | head -1)
  echo "$b enc=$enc prov=$prov key=$hw"
done
echo "--- drivers (names)"
ls -1 $W/Windows/System32/drivers/ | grep -iE "elish|qcgpio|qctree|qcwlan|qci2c|qcpep|qcspmi|nvtn|nt36"
echo "--- DriverStore elish/nvt"
ls -d $W/Windows/System32/DriverStore/FileRepository/*elish* 2>/dev/null
ls -d $W/Windows/System32/DriverStore/FileRepository/*nvt* 2>/dev/null
echo DONE_INVENTORY2
