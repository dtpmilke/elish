# DSI1 command-DMA in signed r9

All code addresses are RVAs in the signed PE. The archive QCDX-r9-ARM64-listing.zip contains the entire executable image listing with per-section hashes in coverage.json.

## Register mapping

The load at 0x105794 uses QCDX+0x1c6fb0, the global pointer to the mapped display block. The retained caller frame at 0xf4154 had X19=fffff802296a6000 so the pointer slot in this boot is fffff802296a6fb0. For handle 0x10101, low byte 1 selects DSI1, adding 0x2000 to the controller-0 offset 0x94000. Android elish.dts lines 31182–31194 give the physical DSI1 resource 0x0ae96000, size 0x400, local MDSS interrupt 5 and byte, byte-interface, pixel and escape clocks. The MDSS parent interrupt uses SPI 83 level high (lines 22064–22077). These are device-tree identifiers. The Windows interrupt vector requires its own runtime evidence. The primary display's resource lists both controllers and both PHYs (39465–39470).

| Register | Offset from global pointer value | Physical address in DTS |
|---|---:|---:|
| DSI_CTRL | 0x96004 | 0x0ae96004 |
| DSI_STATUS | 0x96008 | 0x0ae96008 |
| DSI_ACK_ERR_STATUS | 0x96068 | 0x0ae96068 |
| DSI_CMD_MODE_DMA_SW_TRIGGER | 0x96090 | 0x0ae96090 |
| DSI_INT_CTRL | 0x96110 | 0x0ae96110 |

The vendor register header is data/share/drv/linux-ref/xiaomi-elish-r-oss/techpack/display/msm/dsi/dsi_ctrl_reg.h. Its companion dsi_ctrl_hw_cmn.c at lines 888–891, 925–952 and 974–977 implements command DMA done status on bit 0, write-one-to-clear on bit 0 and command DMA IRQ enable on bit 1.

## Order of operations

The command worker's saved frame uses SP=fffff2099c807db0, X20=0x10101, W23=1, W24=0 and W26=1. Both worker-retry-locals captures have [SP+0x20]=3 and [SP+0x5c]=0x10. The former selects the two-port treatment. At 0xf3fac–0xf3fc4 the first iteration ORs bit 3 into the flags, whereas the second clears bit 3 and sets bit 4. At 0xf4090 the error path clears bit 0 and carries these trigger flags into the same-port retry. As a result:

1. Before the wait, 0xf40d0 calls 0x1018d8 with the third argument 1 for event mode. This invokes operation 7 on the current handle. The jump table entry at 0x101260 leads to 0x100ba8. In this setting the routine reads raw DSI_INT_CTRL at 0x100c10, ORs in bit 1 at 0x100c18, and writes the word at 0x100c58. Since no code clears bit 0 out of the written word, a pre-existing completion in this read would be acknowledged by this mask update. The raw value before OR is W11 at 0x100c14, W20=port and X25=handle.
2. When bit 3 is set, 0xf4110 and 0xf4114 write 1 to the two controllers' SW_TRIGGER registers consecutively. With bits 3 and 4 both clear, 0xf4124 calls 0x1283b0, which writes 1 to the selected controller at 0x1283dc. With the measured flags 0x10, 0xf40f8 branches to 0xf411c, then 0xf411c branches directly to 0xf4128. Neither explicit start executes for these port-1 attempts. The first-controller path can start both controllers before the second iteration arms its local enable. The available snapshots begin long after that original transaction.
3. The event wait at 0xf4150 enters 0x105660 with X2=0 and X3 pointing to the 72 ms timeout. It branches at 0x1056f8 directly to the kernel wait path (0x1058bc). The reads of DSI_INT_CTRL at 0x1057a0 and 0x10583c belong to a different polling configuration. A trace of these instructions alone cannot answer what the event-mode worker observed.
4. After the event wait, 0xf416c invokes 0x102ea8. It decodes DSI_ACK_ERR_STATUS at 0x127a60, then DSI_STATUS at 0x102f08 and DSI_CTRL at 0x102f68. Because X2 is zero, it skips the helper 0x1276e8. None of those three samples is the requested completion bit.
5. After the diagnostic path, 0xf4320 calls 0x101958 and uses operation 8 to disarm completion for event mode. At 0x100ca4 it calls 0x1272a8 with port W0 and class W1=1. The live raw word is in W10 at 0x1272e0 immediately after 0x1272dc. The driver clears bit 1 and writes the word at 0x127328, also acknowledging bit 0 if that raw read contained it.
6. An explicit completion acknowledgment is implemented separately by 0x127330. Its load at 0x127360 preserves enable fields, and its store at 0x127420 puts 1 in bit 0 when class 1 was requested. This differs from the implicit echo of bit 0 by the enable/disable RMW operations.

A driver-native read with bit 0 set establishes latched hardware completion. A driver-native read with bit 1 set establishes local IRQ enable at that instant only. Either mask RMW could consume a prior completion. The pre-arm zero on a late retry alone does not identify the state when the original two-port start occurred. On the r9 snapshots the explicit trigger skip is established from retained flags; the original transfer ordering, status at arm/disarm and actual interrupt delivery require observations. The 0x104ea0 helper does not contain a direct store to SW_TRIGGER. The previous packet-setup call 0xf4000 is gated by flag bit 0, already cleared in the sampled retries.
