# Release provenance audit

The release tree has nine top-level zones. The manifest covers each zone and
distinguishes source equivalence from a selected slice or a release-specific
wrapper.

- `touch`, `drivers/elishpcie`, and `drivers/elishbat` have byte-equivalent
  source evidence in their dedicated audits/gates.
- `drivers/elishbl` remains `unresolved-provenance`: release is not proven
  equivalent to `backlight2`.
- `acpi` and `display` are selected release slices, not complete mirrors of the
  broad source trees.
- `wifi` and `bluetooth` are release wrappers around independently verified
  patchers; wrapper identity is not assumed from filenames.
- `usb/elishotg` is release-separate from device-mode `elishusb`.
- `uefi` is an overlay for an external Mu-Silicium authority, not a standalone
  local UEFI source tree.

The verifier checks all release-zone coverage, listed files/source references,
and four explicit equivalence relations. It does not sign, package, deploy, or
read the protected `secrets/` and `work/dev/signed/` zones.
