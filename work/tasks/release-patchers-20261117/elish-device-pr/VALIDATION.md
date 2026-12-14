# elish device PR preparation

The source export comes from the local Mu-Silicium elish package used for the Windows bring-up. It contains the platform package and TOML configuration. Device ACPI input is deferred for the initial UEFI test, following the device guide. TouchProbe, the experimental fixed CPU clock driver, and the PCIe driver with a Linux-derived PHY table belong to the follow-up bring-up. [Device porting guide](https://github.com/Project-Silicium/Guides/blob/main/Silicium/Porting/Snapdragon/Device/README.md).

## Build and proof

1. Populate a checkout from current Mu-Silicium and its pinned submodules.
2. Copy `source/Platforms/Xiaomi/elishPkg` and `source/Resources/Configs/elish.toml` into the respective paths.
3. Supply the local elish device tree in `Resources/DTBs/elish.dtb` and the extracted stock UEFI inputs in `Binaries/elish`. The local build script uses the existing copies from the bring-up. Both inputs stay local. Before including any device tree in the public diff, inspect its source for serial numbers, MAC addresses, and boot arguments, and verify the resulting image on hardware.
4. Build the DEBUG image with `python3 build_uefi.py -d elish -r DEBUG`. Record the upstream commit and the image SHA-256. [Build instructions](https://github.com/Project-Silicium/Mu-Silicium/blob/main/Building.md).
5. Boot that exact image on the test tablet and photograph the DEBUG UEFI at BDS. Check the frame for identifiers before attaching it. Mark the hardware checklist from that test. [Device support PR template](https://github.com/Project-Silicium/Mu-Silicium/blob/main/.github/PULL_REQUEST_TEMPLATE/device-support.md).

For a reproducible review, the platform needs an upstream-agreed location or setup for the stock UEFI inputs. The existing factory extracts, live device tree, ACPI dumps, and generated boot images belong to the local test environment.
