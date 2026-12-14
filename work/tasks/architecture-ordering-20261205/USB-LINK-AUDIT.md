# elishusb / elishlink source and caller audit

## elishusb

- The documented current source is `data/share/src/elishusb/elishusb.c`,
  296 lines, SHA-256
  `EC598E4C684D2440FDC9AC99920EB265E685E4436C07DB238CA6F46CEC465028`.
- `data/share/src/elishusb/elishusb.c.pre-ms` and
  `data/xe/elish-windows/drivers/elishusb/elishusb.c` are identical historical
  copies: 239 lines, SHA-256
  `A0931ADE9472C77974739EE58E4186F248403B523FCAADDD63FE87072B316FE3`.
- `work/dev/fixes/elishusb/elishusb.c` is a separate 298-line candidate,
  SHA-256
  `4AA3068CBC6DDDEE69EC6B70E99D204B101BB5D68D038C9FD5D265B62D687ED8`.
  Its report records an unsigned build and a signed evidence hash, but does not
  make it the current source of truth.
- `release/usb/elishotg.c` is a different 113-line host/OTG driver. The release
  README explicitly disables the device-mode `elishusb.sys` before using it;
  therefore `elishotg` is a separate release component, not a derived
  `elishusb` implementation.

## elishlink

- The documented current source is `data/share/src/elishlink/elishlink.c`,
  744 lines, SHA-256
  `66772A2F487BC4C6BF9F5D92B65B7DA8189FEFF7FA3F643A2D1D59BEBFCF7CA9`.
- `data/share/src/elishlink/elishlink.c.pre-hiber` and
  `data/xe/elish-windows/drivers/elishlink/elishlink.c` are identical
  historical copies: 745 lines, SHA-256
  `54FD3E6BBDFDB3C189F6BDE4CF84FF2E3E5EF6D527D06A4BCCF27ED516CDB6B5`.
- `work/dev/fixes/elishlink/elishlink.c` is a separate 789-line candidate,
  SHA-256
  `480F502587E477646CB2840E381BA82B0821EA408B3F9359703DE10CAAD02882`.
  `work/dev/fixes/REPORT.md` documents the diagnostic toggle and clean-stop
  changes, but `docs/MODULES-2026-11-15.md` also records the unauthenticated
  remote-execution risk and recommends excluding it from a default release.
- No release source or release caller for `elishlink` is present in the current
  `release/` tree. It must not be inferred from `elishotg`.

## Caller boundary

The current evidence is documentation and historical package/runtime records,
not a new device action. The machine-readable manifest deliberately leaves the
local `fixes` variants as `candidate-evidence` with no asserted caller. This
prevents a signed artifact or an old checkpoint from silently becoming a
canonical build input. No source was deleted, signed, deployed, or tested on
the tablet.
