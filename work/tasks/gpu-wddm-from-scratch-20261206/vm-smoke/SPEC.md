# AMD64 WDDM guest smoke

Dedicated local Hyper-V Gen 2 VM, Windows 11 LTSC evaluation x64
build 26100, 4 vCPU, 8 GiB RAM, dynamic 80 GiB virtual disk and no
virtual switch. Baseline secure boot and vTPM for installation.

Run check-script.py on New-SmokeVm.ps1 before running it in elevated
Windows PowerShell. The observable result is a newly created and started
Elish-A6xx-Smoke-x64 VM with the verified x64 media attached.

## Guest run sequence

1. Complete Windows setup in VMConnect. Use a dedicated local guest administrator.
2. Shut down the guest before running Invoke-GuestSmoke.ps1 -Phase DebugFirmware
   in elevated Windows PowerShell. This creates the baseline checkpoint, changes
   firmware settings for the named VM only, and assigns its private serial pipe.
3. Run -Phase Prepare with guest credentials. Test-sign the catalog in the guest,
   record hashes, and enable guest TESTSIGNING and COM debugging.
4. Attach elevated x64 KD to the lab pipe, log to this directory and reboot the
   guest. Set the load exception for ElishA6xxVm.sys before -Phase Probe.
5. At the module-load break, check the module name and hash against the captured
   binary, then run amd64-breakpoints.kd and continue. Record each ENTER and
   RETURN. If no module-load break occurs, use SetupAPI and Code Integrity to
   locate the earlier failure.

- Host KD transport: `kd.exe -k com:pipe,port=\\.\pipe\ElishA6xxSmoke,resets=0,reconnect`.
- KD start: `.logopen C:\elish-pc\work\tasks\gpu-wddm-from-scratch-20261206\vm-smoke\kd-guest.log`, then `sxe ld:ElishA6xxVm.sys` and `g`.
- Breakpoints refer to SHA-256 `CA1D31B98AD32358FD05C4EA1A1DA79E914DD9B6B104B3A372285FB15C444C6F`. Do not use the addresses with a rebuilt image.

After guest setup, save a checkpoint before testing. Use a copy of
the validated AMD64 package. User authorized test signing, TESTSIGNING and
debugging only in the guest. Record input and signed-copy hashes.
Gather SetupAPI, Kernel-PnP and CodeIntegrity evidence. Attribute
DriverEntry, Add, Start and cleanup status only to direct callback
observations; preserve any earlier blocker and distinguish it from a
Start status. Never target the host or tablet for driver or boot changes.
