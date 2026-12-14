DefinitionBlock ("", "SSDT", 2, "QCOMM ", "TEST", 1)
{
    External (\_SB.MMU1, DeviceObj)
    Scope (\_SB.MMU1)
    {
        Method (_HRV, 0, NotSerialized) { Return (0x0002) }
    }
}
