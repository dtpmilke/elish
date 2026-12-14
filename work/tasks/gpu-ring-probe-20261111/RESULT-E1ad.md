# E1ad (2026-11-12 09:36–09:45)
- ESP: esp-fixed-1112-0928.img (sha256 4b9bf6bd…), записана пользователем, ESP_WRITE_VERIFIED. Один gpu-arm.
- Всё до GetNodePerfData как в E1ac: [PATCH] 0x2b4588/0x2aca14/0x2b0fd8 легли, IDLE-RET w0=1, SKIP-B3, QCR-правка, ENUM-RET 0, INIT-RET 0, SKIP-RPM, все DpiFdo* возвраты 0 (кроме ожидаемого c00000bb у одного DpiFdoInitiali-RET).
- НОВОЕ: правка E1ad 0x283f90 НЕ применена: `dd qcdxkm8250+0x283f90` -> "Memory access error" (страница не резидентна при загрузке модуля).
- Итог: BSOD 0x50, адрес ffff81fc38581fa8, pc qcdx+0x284038 (тот же, что E1aa/E1ac). Цель в target_fatal, нужен .reboot (допуск).
- E1ae: preset-e1ae.kd = E1ad + повтор правки внутри DxgkCommitGdiViewIds (после StartDevice). Не гарантирует: BSOD может прийти раньше.
