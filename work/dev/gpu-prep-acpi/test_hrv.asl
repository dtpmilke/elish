DefinitionBlock ("", "SSDT", 2, "QCOMM ", "TEST", 1)
{
    External (\_SB.MMU1, DeviceObj)
    Scope (\_SB.MMU1)
    {
        Name (_HRV, 0x0002)
    }
}
