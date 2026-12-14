# Subsystem catalog guard

`SOURCE-REGISTRY.json` remains the only path-bearing source of truth. This
guard derives a logical catalog view from its module IDs and path roles;
`MODULE-OWNERSHIP.json` is a path-free approval overlay and does not duplicate
the registry's paths.

Current offline result:

- 42 modules and 399 registered paths;
- source/build/artifact/offline-test evidence is derived from role classes;
- policy-gate and external modules may intentionally lack source/build/artifact
  evidence;
- owner is **explicitly pending approval** in the overlay;
- lifecycle is **explicitly pending approval** in the overlay; `authorityState`
  is deliberately not treated as lifecycle.

The current inventory reports `OwnershipRecords=42`, `OwnersAssigned=0` and
`LifecycleFields=0`. Pending records must keep owner/lifecycle empty; approved
records must provide both fields, and every registry module must have exactly
one overlay record.
`-RequireComplete` is therefore an intentionally failing approval gate until
those decisions are supplied explicitly.

`verify-subsystem-catalog.ps1` is an inventory guard by default. Its
`-RequireComplete` mode is the future approval gate and must remain failing
until owners and the missing evidence are resolved. No deployment, signing,
device, or release approval is implied by a PASS in inventory mode.
