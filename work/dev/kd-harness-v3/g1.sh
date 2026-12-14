export KD_DIR='C:/elish-pc/work/dev/kd-harness-v3/testroot-g'
bash 'C:/elish-pc/work/dev/kd-harness-v3/kd-cmd.sh' 'bu qcdxkm8250+0x1d194 ".echo [H4-TIMEOUT]; r w0; r $t0 = poi(@sp+0x30); dq @$t0+0xfd0 L6; dd @x20+0x840 L1; .echo [H4-DONE]; g"' 30
