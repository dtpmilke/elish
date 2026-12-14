import json, subprocess, re, time, sys
LOG=r'C:\kd\out.log'
KD_TOOLS=r'C:\elish-pc\tools\kd-v3'
# kickloop19: наблюдатель D3D-теста (E1by). usage: kickloop19.py <секунд> <delay s после KICK до проверки fence>
# На КАЖДОМ KICK: R, fence-страница F, декодирование нового сегмента кольца (пакеты type7/type4, IB). Через delay: break-in, F+8 != F+0 => STALL:
# снимок регистров CP (RBBM_INT_0/STATUS, CP_HW_FAULT/INT/PROTECT_STATUS, RPTR/WPTR, CP_IB1_BASE/REM_SIZE, CP_IB2_*), чтение IB через обход таблиц страниц.
# Кольцо НЕ правится; записей в цель нет.
OUT=r'C:\elish-pc\work\tasks\gpu-ring-probe-20261111\E1by-d3d-observe.log'
DELAY=float(sys.argv[2])
