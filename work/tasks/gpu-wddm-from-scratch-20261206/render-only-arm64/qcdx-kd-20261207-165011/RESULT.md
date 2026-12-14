# One-shot QCDX debug boot, 7 December 2026

The tablet exported the BCD to `C:\Users\localuser\Elish-QCDX-bcd-before-20261207-165017.bak`.
BCDEdit enumerated the exported store. The PC copy matched SHA-256
`2DD1CBF32E453068879694155DF432168047362565F909CF34E1F76B6F16A289`.

The normal loader remained the default. Temporary loader
`{09fb223c-f005-11ee-b486-bf4883c66b15}` was selected once.
KD attached over USB EEM to the temporary B635AACA UEFI boot.
That image enumerated GPU0 as `REV_0D1E` with BasicDisplay. QCDX did
not load, so its pre-cleanup ring could not be collected.
[KD observations](kd-observations.txt).

The ordinary E95616D9 UEFI was launched temporarily. SSH with
the pinned host key verified a fresh Windows boot at
`2026-12-07T17:01:00.6442820+04:00` and removed the temporary loader.
The cleanup checked that the original default and display order matched,
the temporary entry and BootSequence were absent, and kernel debugging
was disabled. GPU0 returned as `REV_011E` with the original Code 43.
[Cleanup and verification](normal-cleanup.log).

No EFI binaries, partitions, Android data, or display driver files
were modified. The single authorized debug boot was used.
