/*
 * SSDT_AUDIO.asl - Clean, Native Windows ACPI Table for Xiaomi Pad 5 Pro (elish / SM8250)
 * 8-channel Cirrus Logic CS35L41 Smart Amplifiers on Qualcomm LPASS / ADSP Architecture
 *
 * Re-enables Qualcomm ADSP Audio Subsystem (SLM1 / ADCM / AUDD)
 * Describes QUP0 SE1 (I2C2) and QUP0 SE3 (I2C4) I2C Controllers
 * Exposes 8x CS35L41 smart amplifiers as standard ACPI nodes (CSC3551 / CLSA0100)
 * Configures GPIO Interrupts, GPIO Reset lines, and ACPI _DSD hardware properties
 */

DefinitionBlock ("SSDT_AUDIO.aml", "SSDT", 2, "QCOMM ", "ELSHAUD", 0x00000001)
{
    External (\_SB.PEP0, DeviceObj)
    External (\_SB.GIO0, DeviceObj)
    External (\_SB.ADSP, DeviceObj)
    External (\_SB.ADSP.SLM1, DeviceObj)
    External (\_SB.I2C5, DeviceObj)
    External (\_SB.I2C8, DeviceObj)
    External (\_SB.IC10, DeviceObj)
    External (\_SB.SPI4, DeviceObj)

    // =========================================================================
    // 1. Re-enable Qualcomm ADSP Audio Subsystem (SLM1 / ADCM / AUDD)
    // In stock DSDT, SLM1 has _STA = 0 which blocks Windows from enumerating
    // the Qualcomm WaveRT Audio Miniport (AUDD\QCOM252C) and Audio Device (ADCM\QCOM2525)
    // =========================================================================
    Scope (\_SB.ADSP.SLM1)
    {
        Method (_STA, 0, Serialized)
        {
            Return (0x0F) // Device present, enabled, showing in UI, functioning
        }
    }

    // =========================================================================
    // 2. Hide conflicting / unpopulated reference MTP devices
    // =========================================================================
    Scope (\_SB.I2C5) { Method (_STA, 0, Serialized) { Return (Zero) } }
    Scope (\_SB.I2C8) { Method (_STA, 0, Serialized) { Return (Zero) } }
    Scope (\_SB.IC10) { Method (_STA, 0, Serialized) { Return (Zero) } }
    Scope (\_SB.SPI4) { Method (_STA, 0, Serialized) { Return (Zero) } }

    Scope (\_SB)
    {
        // =====================================================================
        // 3. I2C Bus Controllers
        // =====================================================================

        // QUP0 SE1 (SE10): Physical Base 0x00984000, GSIV 634 (SPI 602 = 0x27A)
        Device (I2C2)
        {
            Name (_HID, "QCOM2511")
            Name (_SUB, "MTP08250")
            Name (_UID, 0x02)
            Name (_DEP, Package (One) { \_SB.PEP0 })
            Name (_CCA, Zero)
            Method (_STA, 0, Serialized) { Return (0x0F) }
            Method (_CRS, 0, Serialized)
            {
                Name (RBUF, ResourceTemplate ()
                {
                    Memory32Fixed (ReadWrite, 0x00984000, 0x00004000)
                    Interrupt (ResourceConsumer, Level, ActiveHigh, Exclusive, ,, ) { 0x0000027A }
                })
                Return (RBUF)
            }

            // -----------------------------------------------------------------
            // Amplifiers on I2C2: BRH, BLH, BRL, BLL
            // -----------------------------------------------------------------

            // AMP1: Bottom Right High (BRH) - Address 0x40
            Device (AMP1)
            {
                Name (_HID, "CSC3551")
                Name (_CID, "CLSA0100")
                Name (_UID, 0x01)
                Method (_STA, 0, Serialized) { Return (0x0F) }

                Method (_CRS, 0, Serialized)
                {
                    Name (RBUF, ResourceTemplate ()
                    {
                        I2cSerialBusV2 (0x0040, ControllerInitiated, 400000,
                            AddressingMode7Bit, "\\_SB.I2C2", 0x00, ResourceConsumer, , Exclusive, )
                        GpioInt (Edge, ActiveHigh, Exclusive, PullDown, 0x0000,
                            "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 7 }
                        GpioIo (Exclusive, PullNone, 0x0000, 0x0000,
                            IoRestrictionOutputOnly, "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 6 }
                    })
                    Return (RBUF)
                }

                Name (_DSD, Package ()
                {
                    ToUUID ("daffd814-6eba-4d8c-8a91-bc9bbf4aa301"),
                    Package ()
                    {
                        Package () { "cirrus,dev-index", 0 },
                        Package () { "cirrus,speaker-position", 1 }, // 1 = Right, 0 = Left
                        Package () { "cirrus,sound-name-prefix", "BRH" },
                        Package () { "cirrus,boost-type", 0 },        // Internal boost
                        Package () { "cirrus,boost-peak-milliamp", 4000 },
                        Package () { "cirrus,boost-ind-nanohenry", 1000 },
                        Package () { "cirrus,boost-cap-microfarad", 15 },
                        Package () { "cirrus,asp-sdout-hiz", 3 },
                        Package () { "cirrus,temp-warn-threshold", 3 },
                        Package () { "cirrus,gpio2-func", 2 }         // 2 = Interrupt
                    }
                })
            }

            // AMP2: Bottom Left High (BLH) - Address 0x41
            Device (AMP2)
            {
                Name (_HID, "CSC3551")
                Name (_CID, "CLSA0100")
                Name (_UID, 0x02)
                Method (_STA, 0, Serialized) { Return (0x0F) }

                Method (_CRS, 0, Serialized)
                {
                    Name (RBUF, ResourceTemplate ()
                    {
                        I2cSerialBusV2 (0x0041, ControllerInitiated, 400000,
                            AddressingMode7Bit, "\\_SB.I2C2", 0x00, ResourceConsumer, , Exclusive, )
                        GpioInt (Edge, ActiveHigh, Exclusive, PullDown, 0x0000,
                            "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 67 } // 0x43
                        GpioIo (Exclusive, PullNone, 0x0000, 0x0000,
                            IoRestrictionOutputOnly, "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 62 } // 0x3E
                    })
                    Return (RBUF)
                }

                Name (_DSD, Package ()
                {
                    ToUUID ("daffd814-6eba-4d8c-8a91-bc9bbf4aa301"),
                    Package ()
                    {
                        Package () { "cirrus,dev-index", 1 },
                        Package () { "cirrus,speaker-position", 0 }, // Left
                        Package () { "cirrus,sound-name-prefix", "BLH" },
                        Package () { "cirrus,boost-type", 0 },
                        Package () { "cirrus,boost-peak-milliamp", 4000 },
                        Package () { "cirrus,boost-ind-nanohenry", 1000 },
                        Package () { "cirrus,boost-cap-microfarad", 15 },
                        Package () { "cirrus,asp-sdout-hiz", 3 },
                        Package () { "cirrus,temp-warn-threshold", 3 },
                        Package () { "cirrus,gpio2-func", 2 }
                    }
                })
            }

            // AMP3: Bottom Right Low / Woofer (BRL) - Address 0x42
            Device (AMP3)
            {
                Name (_HID, "CSC3551")
                Name (_CID, "CLSA0100")
                Name (_UID, 0x03)
                Method (_STA, 0, Serialized) { Return (0x0F) }

                Method (_CRS, 0, Serialized)
                {
                    Name (RBUF, ResourceTemplate ()
                    {
                        I2cSerialBusV2 (0x0042, ControllerInitiated, 400000,
                            AddressingMode7Bit, "\\_SB.I2C2", 0x00, ResourceConsumer, , Exclusive, )
                        GpioInt (Edge, ActiveHigh, Exclusive, PullDown, 0x0000,
                            "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 100 } // 0x64
                        GpioIo (Exclusive, PullNone, 0x0000, 0x0000,
                            IoRestrictionOutputOnly, "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 69 } // 0x45
                    })
                    Return (RBUF)
                }

                Name (_DSD, Package ()
                {
                    ToUUID ("daffd814-6eba-4d8c-8a91-bc9bbf4aa301"),
                    Package ()
                    {
                        Package () { "cirrus,dev-index", 2 },
                        Package () { "cirrus,speaker-position", 1 }, // Right Woofer
                        Package () { "cirrus,sound-name-prefix", "BRL" },
                        Package () { "cirrus,boost-type", 0 },
                        Package () { "cirrus,boost-peak-milliamp", 4000 },
                        Package () { "cirrus,boost-ind-nanohenry", 1000 },
                        Package () { "cirrus,boost-cap-microfarad", 15 },
                        Package () { "cirrus,asp-sdout-hiz", 3 },
                        Package () { "cirrus,temp-warn-threshold", 3 },
                        Package () { "cirrus,gpio2-func", 2 }
                    }
                })
            }

            // AMP4: Bottom Left Low / Woofer (BLL) - Address 0x43
            Device (AMP4)
            {
                Name (_HID, "CSC3551")
                Name (_CID, "CLSA0100")
                Name (_UID, 0x04)
                Method (_STA, 0, Serialized) { Return (0x0F) }

                Method (_CRS, 0, Serialized)
                {
                    Name (RBUF, ResourceTemplate ()
                    {
                        I2cSerialBusV2 (0x0043, ControllerInitiated, 400000,
                            AddressingMode7Bit, "\\_SB.I2C2", 0x00, ResourceConsumer, , Exclusive, )
                        GpioInt (Edge, ActiveHigh, Exclusive, PullDown, 0x0000,
                            "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 126 } // 0x7E
                        GpioIo (Exclusive, PullNone, 0x0000, 0x0000,
                            IoRestrictionOutputOnly, "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 49 } // 0x31
                    })
                    Return (RBUF)
                }

                Name (_DSD, Package ()
                {
                    ToUUID ("daffd814-6eba-4d8c-8a91-bc9bbf4aa301"),
                    Package ()
                    {
                        Package () { "cirrus,dev-index", 3 },
                        Package () { "cirrus,speaker-position", 0 }, // Left Woofer
                        Package () { "cirrus,sound-name-prefix", "BLL" },
                        Package () { "cirrus,boost-type", 0 },
                        Package () { "cirrus,boost-peak-milliamp", 4000 },
                        Package () { "cirrus,boost-ind-nanohenry", 1000 },
                        Package () { "cirrus,boost-cap-microfarad", 15 },
                        Package () { "cirrus,asp-sdout-hiz", 3 },
                        Package () { "cirrus,temp-warn-threshold", 3 },
                        Package () { "cirrus,gpio2-func", 2 }
                    }
                })
            }
        }

        // QUP0 SE3 (SE11): Physical Base 0x0098C000, GSIV 636 (SPI 604 = 0x27C)
        Device (I2C4)
        {
            Name (_HID, "QCOM2511")
            Name (_SUB, "MTP08250")
            Name (_UID, 0x04)
            Name (_DEP, Package (One) { \_SB.PEP0 })
            Name (_CCA, Zero)
            Method (_STA, 0, Serialized) { Return (0x0F) }
            Method (_CRS, 0, Serialized)
            {
                Name (RBUF, ResourceTemplate ()
                {
                    Memory32Fixed (ReadWrite, 0x0098C000, 0x00004000)
                    Interrupt (ResourceConsumer, Level, ActiveHigh, Exclusive, ,, ) { 0x0000027C }
                })
                Return (RBUF)
            }

            // -----------------------------------------------------------------
            // Amplifiers on I2C4: TRH, TLH, TRL, TLL
            // -----------------------------------------------------------------

            // AMP5: Top Right High (TRH) - Address 0x40
            Device (AMP5)
            {
                Name (_HID, "CSC3551")
                Name (_CID, "CLSA0100")
                Name (_UID, 0x05)
                Method (_STA, 0, Serialized) { Return (0x0F) }

                Method (_CRS, 0, Serialized)
                {
                    Name (RBUF, ResourceTemplate ()
                    {
                        I2cSerialBusV2 (0x0040, ControllerInitiated, 400000,
                            AddressingMode7Bit, "\\_SB.I2C4", 0x00, ResourceConsumer, , Exclusive, )
                        GpioInt (Edge, ActiveHigh, Exclusive, PullDown, 0x0000,
                            "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 27 } // 0x1B
                        GpioIo (Exclusive, PullNone, 0x0000, 0x0000,
                            IoRestrictionOutputOnly, "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 50 } // 0x32
                    })
                    Return (RBUF)
                }

                Name (_DSD, Package ()
                {
                    ToUUID ("daffd814-6eba-4d8c-8a91-bc9bbf4aa301"),
                    Package ()
                    {
                        Package () { "cirrus,dev-index", 4 },
                        Package () { "cirrus,speaker-position", 1 }, // Right
                        Package () { "cirrus,sound-name-prefix", "TRH" },
                        Package () { "cirrus,boost-type", 0 },
                        Package () { "cirrus,boost-peak-milliamp", 4000 },
                        Package () { "cirrus,boost-ind-nanohenry", 1000 },
                        Package () { "cirrus,boost-cap-microfarad", 15 },
                        Package () { "cirrus,asp-sdout-hiz", 3 },
                        Package () { "cirrus,temp-warn-threshold", 3 },
                        Package () { "cirrus,gpio2-func", 2 }
                    }
                })
            }

            // AMP6: Top Left High (TLH) - Address 0x41
            Device (AMP6)
            {
                Name (_HID, "CSC3551")
                Name (_CID, "CLSA0100")
                Name (_UID, 0x06)
                Method (_STA, 0, Serialized) { Return (0x0F) }

                Method (_CRS, 0, Serialized)
                {
                    Name (RBUF, ResourceTemplate ()
                    {
                        I2cSerialBusV2 (0x0041, ControllerInitiated, 400000,
                            AddressingMode7Bit, "\\_SB.I2C4", 0x00, ResourceConsumer, , Exclusive, )
                        GpioInt (Edge, ActiveHigh, Exclusive, PullDown, 0x0000,
                            "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 92 } // 0x5C
                        GpioIo (Exclusive, PullNone, 0x0000, 0x0000,
                            IoRestrictionOutputOnly, "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 78 } // 0x4E
                    })
                    Return (RBUF)
                }

                Name (_DSD, Package ()
                {
                    ToUUID ("daffd814-6eba-4d8c-8a91-bc9bbf4aa301"),
                    Package ()
                    {
                        Package () { "cirrus,dev-index", 5 },
                        Package () { "cirrus,speaker-position", 0 }, // Left
                        Package () { "cirrus,sound-name-prefix", "TLH" },
                        Package () { "cirrus,boost-type", 0 },
                        Package () { "cirrus,boost-peak-milliamp", 4000 },
                        Package () { "cirrus,boost-ind-nanohenry", 1000 },
                        Package () { "cirrus,boost-cap-microfarad", 15 },
                        Package () { "cirrus,asp-sdout-hiz", 3 },
                        Package () { "cirrus,temp-warn-threshold", 3 },
                        Package () { "cirrus,gpio2-func", 2 }
                    }
                })
            }

            // AMP7: Top Left Low / Woofer (TLL) - Address 0x42
            Device (AMP7)
            {
                Name (_HID, "CSC3551")
                Name (_CID, "CLSA0100")
                Name (_UID, 0x07)
                Method (_STA, 0, Serialized) { Return (0x0F) }

                Method (_CRS, 0, Serialized)
                {
                    Name (RBUF, ResourceTemplate ()
                    {
                        I2cSerialBusV2 (0x0042, ControllerInitiated, 400000,
                            AddressingMode7Bit, "\\_SB.I2C4", 0x00, ResourceConsumer, , Exclusive, )
                        GpioInt (Edge, ActiveHigh, Exclusive, PullDown, 0x0000,
                            "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 112 } // 0x70
                        GpioIo (Exclusive, PullNone, 0x0000, 0x0000,
                            IoRestrictionOutputOnly, "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 30 } // 0x1E
                    })
                    Return (RBUF)
                }

                Name (_DSD, Package ()
                {
                    ToUUID ("daffd814-6eba-4d8c-8a91-bc9bbf4aa301"),
                    Package ()
                    {
                        Package () { "cirrus,dev-index", 6 },
                        Package () { "cirrus,speaker-position", 0 }, // Left Woofer
                        Package () { "cirrus,sound-name-prefix", "TLL" },
                        Package () { "cirrus,boost-type", 0 },
                        Package () { "cirrus,boost-peak-milliamp", 4000 },
                        Package () { "cirrus,boost-ind-nanohenry", 1000 },
                        Package () { "cirrus,boost-cap-microfarad", 15 },
                        Package () { "cirrus,asp-sdout-hiz", 3 },
                        Package () { "cirrus,temp-warn-threshold", 3 },
                        Package () { "cirrus,gpio2-func", 2 }
                    }
                })
            }

            // AMP8: Top Right Low / Woofer (TRL) - Address 0x43
            Device (AMP8)
            {
                Name (_HID, "CSC3551")
                Name (_CID, "CLSA0100")
                Name (_UID, 0x08)
                Method (_STA, 0, Serialized) { Return (0x0F) }

                Method (_CRS, 0, Serialized)
                {
                    Name (RBUF, ResourceTemplate ()
                    {
                        I2cSerialBusV2 (0x0043, ControllerInitiated, 400000,
                            AddressingMode7Bit, "\\_SB.I2C4", 0x00, ResourceConsumer, , Exclusive, )
                        GpioInt (Edge, ActiveHigh, Exclusive, PullDown, 0x0000,
                            "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 129 } // 0x81
                        GpioIo (Exclusive, PullNone, 0x0000, 0x0000,
                            IoRestrictionOutputOnly, "\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 144 } // 0x90
                    })
                    Return (RBUF)
                }

                Name (_DSD, Package ()
                {
                    ToUUID ("daffd814-6eba-4d8c-8a91-bc9bbf4aa301"),
                    Package ()
                    {
                        Package () { "cirrus,dev-index", 7 },
                        Package () { "cirrus,speaker-position", 1 }, // Right Woofer
                        Package () { "cirrus,sound-name-prefix", "TRL" },
                        Package () { "cirrus,boost-type", 0 },
                        Package () { "cirrus,boost-peak-milliamp", 4000 },
                        Package () { "cirrus,boost-ind-nanohenry", 1000 },
                        Package () { "cirrus,boost-cap-microfarad", 15 },
                        Package () { "cirrus,asp-sdout-hiz", 3 },
                        Package () { "cirrus,temp-warn-threshold", 3 },
                        Package () { "cirrus,gpio2-func", 2 }
                    }
                })
            }
        }
    }
}
