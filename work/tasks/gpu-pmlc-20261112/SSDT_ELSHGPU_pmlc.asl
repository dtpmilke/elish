/* elish (Xiaomi Pad 5 Pro, SM8250, Adreno 650): SSDT ELSHGPU — первый запуск qcdx8250 (ветка A690), ЭКСПЕРИМЕНТ.
 * Сгенерировано tools/gen_ssdt_gpu.py из DSDT v8d. Нужна в паре с DSDT-патчем tools/patch_gpu_v8d.py:
 *   GPU0._CRS -> XCRS, GPU0.RESI -> XESI (тогда здесь определяются новые), STNX "XMPC" -> "DM0H", "XM1G" -> "DM1H".
 *
 * 1) GPU0._CRS/RESI: адреса SM8250 (DT elish live.dts) + НОВЫЙ ресурс GPU_RSCC 0x3DE0000/0x10000.
 *    Без GPU_RSCC драйвер берёт RSCC = GFX_REG_CONT + 0x2d000 (раскладка A640: GMU+0x23000) = 0x3D8D000 — не то;
 *    у A650 RSCC отдельный (Linux a6xx_gmu: a650_family -> mmio "rscc"). Порядок ресурсов _CRS == порядок RESI
 *    (драйвер сопоставляет по индексу, FUN_14025ee08), поэтому GPU_RSCC вставлен ПОСЛЕ GPU_RPMH_CPRF в обоих.
 *    GFX_REGS 0x3D00000 (было 8150 0x2C00000), GFX_REG_CONT 0x3D60000 (GMU 0x3D6A000 внутри), GPU_CC 0x3D90000.
 *    PDC (0xB290000/0xB490000), MDP 0xAE00000, VSYNC GSIV 0x73, GFX GSIV 0x14C (SPI 300), VIDEO 0xAA00000 — как в BBUF
 *    (совпадают с 8250).
 * 2) MMU1 (KGSL SMMU 0x3DA0000): _PS0 включает питание GPU CX ДО того, как qcsmmu прочитает регистры в PrepareHardware:
 *    GCC gpu_memnoc_gfx (0x17100C), gpu_snoc_dvm_gfx (0x171018), GPUCC ahb (0x3D91078), cx_gdsc (0x3D9106C, SW_COLLAPSE=0,
 *    ждём PWR_ON бит31). _PS3 пустой (CX не гасим). DT: kgsl-smmu clocks gcc_gpu_memnoc_gfx, gcc_gpu_snoc_dvm_gfx,
 *    gpu_cc_ahb; vdd-supply = gpu_cx_gdsc.
 * 3) PEP0.H0MD — копия G0MD без TLMMGPIO, PMICVREGVOTE и PMICWLED; PEP0.H1MD — G1MD (CX/GMU), но F1 и PSTATE 1 НЕ гасят cx_gdsc
 *    (иначе простой GPU выключит CX под работающим qcsmmu MMU1 -> зависание шины на первом же TLBI).
 */
DefinitionBlock ("", "SSDT", 2, "QCOMM ", "ELSHGPU", 1)
{
    External (\_SB.GPU0, DeviceObj)
    External (\_SB.MMU1, DeviceObj)
    External (\_SB.PEP0, DeviceObj)

    Scope (\_SB.GPU0)
    {
        // PMLC: таблица компонентов GPU для qcdx (init 0x27f050). Формат восстановлен офлайн (work/tasks/gpu-pmlc-20261112).
        Method (PMLC, 0, NotSerialized)
        {
            Return (Package ()
            {
                0x03, One, One,
                Package ()
                {
                    "COMPONENT", Zero,
                    Buffer (0x10) { 0x47, 0x50, 0x55, 0x30, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x01 },
                    "GPU0", "HW_BLOCK_GRAPHICS",
                    Package () { "ENGINE", "GRAPHICS" },
                    One, One,
                    Package () { "FSTATE", Zero, "ALL_ON", Zero, Zero, Zero },
                    Package ()
                    {
                        "ENGINE_PSTATE_SET", Zero, "GPUCLK", "CORE_CLOCK", One, Zero, "FALSE", Zero,
                        Package () { "PSTATE", Zero, 0x17D78400, Zero }
                    }
                }
            })
        }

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
                Package () { "RESOURCE", "GPU_PDC_SEQ_MEM", "GRAPHICS" },
                Package () { "RESOURCE", "GPU_PDC_REGS", "GRAPHICS" },
                Package () { "RESOURCE", "GPU_CC", "GRAPHICS" },
                Package () { "RESOURCE", "GPU_RPMH_CPRF", "GRAPHICS" },
                Package () { "RESOURCE", "GPU_RSCC", "GRAPHICS" },
                Package () { "RESOURCE", "VIDEO_REGS", "VIDEO" },
                Package () { "RESOURCE", "VIDC_INTERRUPT", "VIDEO" },
                Package () { "RESOURCE", "VIDC_WD_INTERRUPT", "VIDEO" },
                Package () { "RESOURCE", "DSI_PANEL_RESET", "DISPLAY" },
                Package () { "RESOURCE", "DSI_PANEL_MODE_SELECT", "DISPLAY" }
            })
        }
    }

    Scope (\_SB.MMU1)
    {
        OperationRegion (GCCG, SystemMemory, 0x00171000, 0x20)
        Field (GCCG, DWordAcc, NoLock, Preserve)
        {
            Offset (0x0C), GMNC, 32,     // gcc_gpu_memnoc_gfx_clk CBCR 0x17100C
            Offset (0x18), GSDV, 32      // gcc_gpu_snoc_dvm_gfx_clk CBCR 0x171018
        }
        OperationRegion (GPCR, SystemMemory, 0x03D91000, 0x80)
        Field (GPCR, DWordAcc, NoLock, Preserve)
        {
            Offset (0x6C), CXGD, 32,     // gpu_cx_gdsc GDSCR 0x3D9106C
            Offset (0x78), GAHB, 32      // gpu_cc_ahb_clk CBCR 0x3D91078
        }
        Name (PS0R, Zero)                // для отладки: 1 = CX включён, 2 = таймаут PWR_ON
        Method (_PS0, 0, Serialized)
        {
            GMNC |= One                  // CLK_ENABLE
            GSDV |= One
            Local0 = CXGD
            If ((Local0 & 0x80000000) == Zero)
            {
                CXGD = (Local0 & 0xFFFFFFFE)  // SW_COLLAPSE = 0
                Local1 = 0x64
                While (((CXGD & 0x80000000) == Zero) && (Local1 > Zero))
                {
                    Stall (0x0A)
                    Local1--
                }
            }
            GAHB |= One
            If ((CXGD & 0x80000000) == Zero) { PS0R = 0x02 } Else { PS0R = One }
        }
        Method (_PS3, 0, Serialized) { }  // CX не гасим
    }

    Scope (\_SB.PEP0)
    {
        Method (H1MD, 0, NotSerialized)
        {
            Return (Package ()
            {
                Package ()
                {
                    "DEVICE", "\\_SB.GPU0",
                    Package ()
                    {
                        "COMPONENT", One,
                        Package ()
                        {
                            "FSTATE", Zero,
                            Package ()
                            {
                                "ENTER",
                                Package () { "FOOTSWITCH", Package () { "cx_gdsc", One } },
                                Package () { "CLOCK", Package () { "gpu_cc_cxo_clk", One } },
                                Package () { "CLOCK", Package () { "gcc_ddrss_gpu_axi_clk", One } },
                                Package () { "CLOCK", Package () { "gpu_cc_cx_gmu_clk", One } },
                                Package () { "CLOCK", Package () { "gcc_gpu_memnoc_gfx_clk", One } },
                                Package () { "CLOCK", Package () { "gpu_cc_cx_gmu_clk", 0x03, 0x0BEBC200, 0x03 } },  // 200 МГц
                                Package () { "BUSARB", Package () { 0x03, "ICBID_MASTER_GFX3D", "ICBID_SLAVE_EBI1", One, Zero } }
                            }
                        },
                        Package ()
                        {
                            "FSTATE", One,
                            Package ()
                            {
                                "ENTER",      // оригинал ещё гасит memnoc/gmu/axi/cxo и cx_gdsc — убрано
                                Package () { "BUSARB", Package () { 0x03, "ICBID_MASTER_GFX3D", "ICBID_SLAVE_EBI1", Zero, Zero } }
                            }
                        },
                        Package () { "INIT_FSTATE", One },
                        Package () { "PRELOAD_FSTATE", One },
                        Package () { "ABANDON_FSTATE", One },
                        Package ()
                        {
                            "PSTATE_SET", Zero,
                            Package () { "PSTATE", Zero },
                            Package () { "PSTATE", One },   // оригинал: cx_gdsc_wa_gemnoc off, DELAY 1, on — убрано
                            Package () { "PRELOAD_PSTATE", Zero },
                            Package () { "PREPARE_PSTATE", Zero },
                            Package () { "ABANDON_PSTATE", Zero }
                        },
                        Package ()
                        {
                            "PSTATE_SET", One,
                            Package () { "PSTATE", Zero },
                            Package () { "PSTATE", One },
                            Package () { "PRELOAD_PSTATE", One },
                            Package () { "PREPARE_PSTATE", One },
                            Package () { "ABANDON_PSTATE", One }
                        }
                    }
                }
            })
        }

        Method (H0MD, 0, NotSerialized)
        {
            Name (GPCC, Package ()
            {
                Package ()
                {
                    "DEVICE", 
                    "\\_SB.GPU0", 
                    Package ()
                    {
                        "COMPONENT", 
                        Zero, 
                        Package ()
                        {
                            "FSTATE", 
                            Zero
                        }, 

                        Package ()
                        {
                            "FSTATE", 
                            One, 
                            Package ()
                            {
                                "ENTER", 
                                Package ()
                                {
                                    "FOOTSWITCH", 
                                    Package ()
                                    {
                                        "mdss_core_gdsc", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "PSTATE_ADJUST", 
                                    Package ()
                                    {
                                        0x03, 
                                        0x09
                                    }
                                }, 

                                Package ()
                                {
                                    "PSTATE_ADJUST", 
                                    Package ()
                                    {
                                        0x04, 
                                        0x31
                                    }
                                }, 

                                Package ()
                                {
                                    "PSTATE_ADJUST", 
                                    Package ()
                                    {
                                        0x05, 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "PSTATE_ADJUST", 
                                    Package ()
                                    {
                                        0x02, 
                                        0x04
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_xo_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "NPARESOURCE", 
                                    Package ()
                                    {
                                        One, 
                                        "/arc/client/rail_mmcx", 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "gcc_disp_xo_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_APPSS_PROC", 
                                        "ICBID_SLAVE_DISPLAY_CFG", 
                                        Zero, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "EXIT", 
                                Package ()
                                {
                                    "NPARESOURCE", 
                                    Package ()
                                    {
                                        One, 
                                        "/arc/client/rail_mmcx", 
                                        0x40
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_APPSS_PROC", 
                                        "ICBID_SLAVE_DISPLAY_CFG", 
                                        0x047868C0, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "gcc_disp_xo_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_xo_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "FOOTSWITCH", 
                                    Package ()
                                    {
                                        "mdss_core_gdsc", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "PSTATE_ADJUST", 
                                    Package ()
                                    {
                                        0x02, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "PSTATE_ADJUST", 
                                    Package ()
                                    {
                                        0x03, 
                                        One
                                    }
                                }
                            }
                        }, 

                        Package ()
                        {
                            "INIT_FSTATE", 
                            One
                        }, 

                        Package ()
                        {
                            "PRELOAD_FSTATE", 
                            Zero
                        }, 

                        Package ()
                        {
                            "ABANDON_FSTATE", 
                            Zero
                        }, 

                        Package ()
                        {
                            "PSTATE_SET", 
                            Zero, 
                            Package ()
                            {
                                "PSTATE", 
                                Zero
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                One
                            }, 

                            Package ()
                            {
                                "PRELOAD_PSTATE", 
                                Zero
                            }, 

                            Package ()
                            {
                                "PREPARE_PSTATE", 
                                Zero
                            }, 

                            Package ()
                            {
                                "ABANDON_PSTATE", 
                                Zero
                            }
                        }, 

                        Package ()
                        {
                            "PSTATE_SET", 
                            One, 
                            Package ()
                            {
                                "PSTATE", 
                                Zero, 
                                Package ()
                                {
                                    "FOOTSWITCH", 
                                    Package ()
                                    {
                                        "mdss_core_gdsc", 
                                        One
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                One, 
                                Package ()
                                {
                                    "FOOTSWITCH", 
                                    Package ()
                                    {
                                        "mdss_core_gdsc", 
                                        0x02
                                    }
                                }
                            }
                        }, 

                        Package ()
                        {
                            "PSTATE_SET", 
                            0x02, 
                            Package ()
                            {
                                "PSTATE", 
                                Zero, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_EBI1", 
                                        0x2FAF0800, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_ROTATOR", 
                                        "ICBID_SLAVE_EBI1", 
                                        0x2FAF0800, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "gcc_disp_hf_axi_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "gcc_disp_sf_axi_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rscc_ahb_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rscc_vsync_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_ahb_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_vsync_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_pclk0_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rot_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_esc0_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte0_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte0_intf_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_pclk1_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_esc1_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte1_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte1_intf_clk", 
                                        One
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                One, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_EBI1", 
                                        0x2FAF0800, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_ROTATOR", 
                                        "ICBID_SLAVE_EBI1", 
                                        0x2FAF0800, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "gcc_disp_hf_axi_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "gcc_disp_sf_axi_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rscc_ahb_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rscc_vsync_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_ahb_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_vsync_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rot_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_pclk0_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_esc0_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte0_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte0_intf_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_pclk1_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_esc1_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte1_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte1_intf_clk", 
                                        One
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x02, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_EBI1", 
                                        0x2FAF0800, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_ROTATOR", 
                                        "ICBID_SLAVE_EBI1", 
                                        0x2FAF0800, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "gcc_disp_hf_axi_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "gcc_disp_sf_axi_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rscc_ahb_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rscc_vsync_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_ahb_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_vsync_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rot_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_pclk0_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_esc0_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte0_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte0_intf_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_pclk1_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_esc1_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte1_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte1_intf_clk", 
                                        0x02
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x03, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_EBI1", 
                                        0x2FAF0800, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_ROTATOR", 
                                        "ICBID_SLAVE_EBI1", 
                                        0x2FAF0800, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "gcc_disp_hf_axi_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "gcc_disp_sf_axi_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rscc_ahb_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rscc_vsync_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_ahb_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_vsync_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rot_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_pclk0_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_esc0_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte0_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte0_intf_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_pclk1_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_esc1_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte1_clk", 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte1_intf_clk", 
                                        One
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x04, 
                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rot_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_pclk0_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_esc0_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte0_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte0_intf_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_pclk1_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_esc1_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte1_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_byte1_intf_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_vsync_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rscc_ahb_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_rscc_vsync_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_ahb_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "gcc_disp_sf_axi_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "gcc_disp_hf_axi_clk", 
                                        0x02
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_ROTATOR", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PRELOAD_PSTATE", 
                                Zero
                            }, 

                            Package ()
                            {
                                "PREPARE_PSTATE", 
                                Zero
                            }, 

                            Package ()
                            {
                                "ABANDON_PSTATE", 
                                Zero
                            }, 

                            Package ()
                            {
                                "CRASHDUMP_PSTATE", 
                                Zero
                            }
                        }, 

                        Package ()
                        {
                            "PSTATE_SET", 
                            0x03, 
                            Package ()
                            {
                                "PSTATE", 
                                Zero, 
                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        0x03, 
                                        0x1B6B0B00, 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_APPSS_PROC", 
                                        "ICBID_SLAVE_DISPLAY_CFG", 
                                        0x047868C0, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                One, 
                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        0x03, 
                                        0x14904840, 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_APPSS_PROC", 
                                        "ICBID_SLAVE_DISPLAY_CFG", 
                                        0x023C3460, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x02, 
                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        0x03, 
                                        0x11E1A300, 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_APPSS_PROC", 
                                        "ICBID_SLAVE_DISPLAY_CFG", 
                                        0x023C3460, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x03, 
                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        0x03, 
                                        0x0BEBC200, 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_APPSS_PROC", 
                                        "ICBID_SLAVE_DISPLAY_CFG", 
                                        0x023C3460, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x04, 
                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        0x03, 
                                        0x0A37CADB, 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_APPSS_PROC", 
                                        "ICBID_SLAVE_DISPLAY_CFG", 
                                        0x0124F800, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x05, 
                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        0x03, 
                                        0x08F0D180, 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_APPSS_PROC", 
                                        "ICBID_SLAVE_DISPLAY_CFG", 
                                        0x0124F800, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x06, 
                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        0x03, 
                                        0x05F5E100, 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_APPSS_PROC", 
                                        "ICBID_SLAVE_DISPLAY_CFG", 
                                        0x0124F800, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x07, 
                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        0x03, 
                                        0x051BD4B0, 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_APPSS_PROC", 
                                        "ICBID_SLAVE_DISPLAY_CFG", 
                                        0x0124F800, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x08, 
                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        0x03, 
                                        0x0124F800, 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_APPSS_PROC", 
                                        "ICBID_SLAVE_DISPLAY_CFG", 
                                        0x0124F800, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x09, 
                                Package ()
                                {
                                    "CLOCK", 
                                    Package ()
                                    {
                                        "disp_cc_mdss_mdp_clk", 
                                        0x03, 
                                        Zero, 
                                        One
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_APPSS_PROC", 
                                        "ICBID_SLAVE_DISPLAY_CFG", 
                                        Zero, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PRELOAD_PSTATE", 
                                One
                            }, 

                            Package ()
                            {
                                "PREPARE_PSTATE", 
                                One
                            }, 

                            Package ()
                            {
                                "ABANDON_PSTATE", 
                                One
                            }, 

                            Package ()
                            {
                                "CRASHDUMP_PSTATE", 
                                One
                            }
                        }, 

                        Package ()
                        {
                            "PSTATE_SET", 
                            0x04, 
                            Package ()
                            {
                                "PSTATE", 
                                Zero, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x00000003AECEF2A0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x00000003AECEF2A0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                One, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x0000000396F76EA0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x0000000396F76EA0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x02, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x000000037F1FEAA0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x000000037F1FEAA0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x03, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x00000003674866A0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x00000003674866A0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x04, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x000000034F70E2A0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x000000034F70E2A0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x05, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x0000000337995EA0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x0000000337995EA0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x06, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x000000031FC1DAA0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x000000031FC1DAA0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x07, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x0000000307EA56A0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x0000000307EA56A0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x08, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x00000002F012D2A0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x00000002F012D2A0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x09, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x00000002D83B4EA0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x00000002D83B4EA0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x0A, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x00000002C063CAA0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x00000002C063CAA0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x0B, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x00000002A88C46A0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x00000002A88C46A0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x0C, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x0000000290B4C2A0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x0000000290B4C2A0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x0D, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x0000000278DD3EA0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x0000000278DD3EA0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x0E, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x000000026105BAA0
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x000000026105BAA0
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x0F, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x000000025B8E7F80
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x000000025B8E7F80
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x10, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x000000023C346000
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x000000023C346000
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x11, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x00000002245CDC00
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x00000002245CDC00
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x12, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x000000020C855800
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x000000020C855800
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x13, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x00000001F4ADD400
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x00000001F4ADD400
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x14, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x00000001DCD65000
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x00000001DCD65000
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x15, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x00000001C4FECC00
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x00000001C4FECC00
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x16, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x00000001AD274800
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x00000001AD274800
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x17, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x00000001954FC400
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x00000001954FC400
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x18, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x000000017D784000
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x000000017D784000
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x19, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x0000000165A0BC00
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x0000000165A0BC00
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x1A, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x000000014DC93800
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x000000014DC93800
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x1B, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x0000000135F1B400
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x0000000135F1B400
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x1C, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x000000011E1A3000
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x000000011E1A3000
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x1D, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x000000010642AC00
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x000000010642AC00
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x1E, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0xEE6B2800
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0xEE6B2800
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x1F, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0xD693A400
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0xD693A400
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x20, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0xBEBC2000
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0xBEBC2000
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x21, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0xA6E49C00
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0xA6E49C00
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x22, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x8F0D1800
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x8F0D1800
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x23, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x77359400
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x77359400
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x24, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x5F5E1000
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x5F5E1000
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x25, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x59682F00
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x59682F00
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x26, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x53724E00
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x53724E00
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x27, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x4D7C6D00
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x4D7C6D00
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x28, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x47868C00
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x47868C00
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x29, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x4190AB00
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x4190AB00
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x2A, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x3B9ACA00
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x3B9ACA00
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x2B, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x35A4E900
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x35A4E900
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x2C, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x2FAF0800
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x2FAF0800
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x2D, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x29B92700
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x29B92700
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x2E, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x23C34600
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x23C34600
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x2F, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x1DCD6500
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x1DCD6500
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x30, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        0x17D78400
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        0x17D78400
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                0x31, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PRELOAD_PSTATE", 
                                0x23
                            }, 

                            Package ()
                            {
                                "PREPARE_PSTATE", 
                                0x23
                            }, 

                            Package ()
                            {
                                "ABANDON_PSTATE", 
                                0x23
                            }, 

                            Package ()
                            {
                                "CRASHDUMP_PSTATE", 
                                0x23
                            }
                        }, 

                        Package ()
                        {
                            "PSTATE_SET", 
                            0x05, 
                            Package ()
                            {
                                "PSTATE", 
                                Zero, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        0x2FAF0800, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PSTATE", 
                                One, 
                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MDP0", 
                                        "ICBID_SLAVE_MNOC_HF_MEM_NOC", 
                                        Zero, 
                                        Zero
                                    }
                                }, 

                                Package ()
                                {
                                    "BUSARB", 
                                    Package ()
                                    {
                                        0x03, 
                                        "ICBID_MASTER_MNOC_HF_MEM_NOC", 
                                        "ICBID_SLAVE_EBI1", 
                                        Zero, 
                                        Zero
                                    }
                                }
                            }, 

                            Package ()
                            {
                                "PRELOAD_PSTATE", 
                                Zero
                            }, 

                            Package ()
                            {
                                "PREPARE_PSTATE", 
                                Zero
                            }, 

                            Package ()
                            {
                                "ABANDON_PSTATE", 
                                Zero
                            }
                        }
                    }
                }
            })
            Return (GPCC) /* \_SB_.PEP0.H0MD.GPCC */
        }
    }
}
