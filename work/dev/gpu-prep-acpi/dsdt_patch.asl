DefinitionBlock ("", "DSDT", 2, "QCOMM ", "PATCH ", 1)
{
    External (\_SB.MMU1, DeviceObj)
    Scope (\_SB.MMU1)
    {
        // Remove Alias (\_SB.SVMJ, _HRV)
        // Since we can't 'remove' a line in a patch without full DSDT replace,
        // this is a placeholder for the DSDT patch process.
    }
}
