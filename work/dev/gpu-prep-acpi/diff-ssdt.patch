DefinitionBlock ("", "SSDT", 2, "QCOMM ", "ELSHGP", 1)
{
    External (\_SB.GPU0, DeviceObj)
    External (\_SB.MMU1, DeviceObj)

    Scope (\_SB.MMU1)
    {
        // B9 fix: Override _HRV
        // DSDT Alias removal patch will handle the existence issue.
        Method (_HRV, 0, NotSerialized) { Return (0x0002) }
    }

    Scope (\_SB.GPU0)
    {
        // B11 fix: Add HFI IRQ 0x150/0x151 to _CRS and RESI
        Method (_CRS, 0, NotSerialized)
        {
            Return (ResourceTemplate ()
            {
                Memory32Fixed (ReadWrite, 0x0AE00000, 0x00140000)   // 0  MDP_REGS
                Memory32Fixed (ReadWrite, 0x088E0000, 0x000F4000)   // 1  DP_PHY_REGS
                Interrupt (ResourceConsumer, Level, ActiveHigh, Exclusive, ,, ) { 0x00000073 }  // 2  VSYNC_INTERRUPT (MDSS SPI 83)
                Memory32Fixed (ReadWrite, 0x03D00000, 0x00040000)   // 3  GFX_REGS (kgsl_3d0_reg_memory)
                Memory32Fixed (ReadWrite, 0x03D60000, 0x0003F000)   // 4  GFX_REG_CONT (cx_dbgc 0x3D61000, GMU 0x3D6A000, GPUCC)
                Interrupt (ResourceConsumer, Level, ActiveHigh, Exclusive, ,, ) { 0x0000014C }  // 5  GFX_INTERRUPT (SPI 300)
                Interrupt (ResourceConsumer, Level, ActiveHigh, Exclusive, ,, ) { 0x00000150 }  // NEW  HFI_INTERRUPT
                Interrupt (ResourceConsumer, Level, ActiveHigh, Exclusive, ,, ) { 0x00000151 }  // NEW  GMU_INTERRUPT
                Memory32Fixed (ReadWrite, 0x0B290000, 0x0000FFFF)   // 6  GPU_PDC_SEQ_MEM (как BBUF)
                Memory32Fixed (ReadWrite, 0x0B490000, 0x00010000)   // 7  GPU_PDC_REGS   (как BBUF)
                Memory32Fixed (ReadWrite, 0x03D90000, 0x00009000)   // 8  GPU_CC
                Memory32Fixed (ReadWrite, 0x0C200000, 0x0000FFFF)   // 9  GPU_RPMH_CPRF (как BBUF)
                Memory32Fixed (ReadWrite, 0x03DE0000, 0x00010000)   // 10 GPU_RSCC (НОВЫЙ, DT "rscc")
                Memory32Fixed (ReadWrite, 0x0AA00000, 0x00200000)   // 11 VIDEO_REGS
                Interrupt (ResourceConsumer, Level, ActiveHigh, Exclusive, ,, ) { 0x000000CE }  // 12 VIDC_INTERRUPT
                Interrupt (ResourceConsumer, Level, ActiveHigh, Exclusive, ,, ) { 0x000000CF }  // 13 VIDC_WD_INTERRUPT
            })
        }
        
        Method (RESI, 0, NotSerialized)
        {
            Return (Package ()
            {
                0x03,
                Zero,
                Package () { "RESOURCE", "MDP_REGS", "DISPLAY" },
                Package () { "RESOURCE", "DP_PHY_REGS", "DISPLAY" },
                Package () { "RESOURCE", "VSYNC_INTERRUPT", "DISPLAY" },
                Package () { "RESOURCE", "GFX_REGS", "GRAPHICS" },
                Package () { "RESOURCE", "GFX_REG_CONT", "GRAPHICS" },
                Package () { "RESOURCE", "GFX_INTERRUPT", "GRAPHICS" },
                Package () { "RESOURCE", "HFI_INTERRUPT", "GRAPHICS" },
                Package () { "RESOURCE", "GMU_INTERRUPT", "GRAPHICS" },
                Package () { "RESOURCE", "GPU_PDC_SEQ_MEM", "GRAPHICS" },
                Package () { "RESOURCE", "GPU_PDC_REGS", "GRAPHICS" },
                Package () { "RESOURCE", "GPU_CC", "GRAPHICS" },
                Package () { "RESOURCE", "GPU_RPMH_CPRF", "GRAPHICS" },
                Package () { "RESOURCE", "GPU_RSCC", "GRAPHICS" },
                Package () { "RESOURCE", "VIDEO_REGS", "VIDEO" },
                Package () { "RESOURCE", "VIDC_INTERRUPT", "VIDEO" },
                Package () { "RESOURCE", "VIDC_WD_INTERRUPT", "VIDEO" }
            })
        }
    }
}
