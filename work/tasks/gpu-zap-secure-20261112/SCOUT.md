# SCOUT ZAP/SECURE_MODE (p1c 52ad1a14; VA=0x140000000+RVA)
1) Биты [ctx+0x1080]
- [факт] 0x2b9068 = загрузчик ZAP: 2 вызова [ctx+0x160] (id 0xd): "SecureUcodeLoad" 0x2b93e8, "SecureUcodeAuthenticate" 0x2b94a0. Успех: 1-й без битов 0xE0000000, 2-й >=0.
- [факт] Бит14 ставится (0x2b9520) только после успеха ОБОИХ. Провал 1-го: бит13 сброшен (0x2b9460). Провал 2-го: биты не тронуты; оба: return 0, лог 0xec6, при бит15&&!бит14 запись 0 в MMIO+0x3d000 (0x2b4f1c).
- [факт] Бит13 = «ZAP нужен», стоит до вызова (0x2b4edc); явной записи не нашёл. Эмиттер 0x1def8: пакет только при бит13&&14; шлёт 0x70e60001,(w2!=0),0x70268000 (WAIT_FOR_IDLE всегда внутри).
2) Блобы
- [факт] a650_zap.elf 60172e9e (13964 Б, PT_LOAD 0x68c) = qcdxkmsuc8150/8250/8280.mbn (data/xe/elish-gpu/fw/Subsystems/ZAP). Копии elishdump/elish-fw/elish-windows идентичны, Android-версия одна; sqe 130a0df5, gmu c744acb1 оттуда же.
- [факт] Windows-пакет qcdxkmsuc8250.mbn b470c006 (PT_LOAD 0x7b0) другой; 8150-epsilon 73c1348f; 8350 4286e51f. Не пробовались.
- [факт] sqe ver&0xfff=0x093 < 0x095 (порог Linux a650).
3) Linux v6.6 a6xx_gpu.c
- [факт] SQE_CNTL=1 → ME_INIT+idle → zap load → SET_SECURE_MODE 0+idle (1419-1436). Без zap: SECVID_TRUST_CNTL=0 CPU (1447). Отдельного HFI-шага перед zap нет (только GMU OOB). qcdx: ZAP до старта CP, кольцо одним WPTR.
Причины (гипотезы)
1. ZAP не завершается на GPU (CP_BUSY): код/регион/TSB/питание.
2. ZAP принят до работающего CP.
3. Android ZAP не подходит, нужен b470c006.
4. SQE 0.93.
Проба (RAM kd): .text 0x2b4584 mov w2,#0 (52800002)→#1 (52800022) = SECURE_MODE 1. Idle ок → виснет выход через ZAP (1-3); виснет → CP/SQE (4).
