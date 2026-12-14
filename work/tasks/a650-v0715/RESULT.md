# ElishA650Render 0.7.15 (development only)

Built from preserved v0.7.14. The render driver's AddDevice path now checks the board-provider CMD DB snapshot before accepting a power profile. The parser validates version and magic, the one BCM section, record bounds, unique labels and addresses, and the live elish GPU resource identities: SN11/CN0 (configuration), SH0/MC0/ACV (memory). It rejects the old SN14/SN15 names. No clock writes, bandwidth votes, PCIe/USB changes or user-mode input paths.

Standalone parser passed on the 4096-byte tablet capture SHA256 e3ae3438165c528ea2b0e68b54af73feeeaad5884e1a0171d5f74975cba4daef; every truncated prefix before the end of the BCM table and ten foreign/corrupt cases were rejected. WDDM mock AddDevice suite passed with 22 invalid profiles, including missing and truncated CMD DB input. ARM64 WDK build, /analyze, InfVerif, Inf2Cat and ApiValidator passed. Driver SHA256 6A663EC2DF1F6F9762FB9249FF5E2E6A54986174A8B99633885714DEF21E16E1.

This is not a deployable repair. ElishRuntimeForPdo remains closed: Windows has no proven native board provider in this driver yet. The parser cannot prove snapshot provenance or the required RPMh vote/power ABI. The original Qualcomm driver, tablet and boot configuration were not changed. Unsigned archive; do not install. Snapshot is supplied explicitly to the PC-only parser test; it is never embedded in the SYS.

Format reference: https://linux.googlesource.com/linux/kernel/git/torvalds/linux/+/7711f4417f1870e4bfbee1a7d501f789255bc7aa/drivers/soc/qcom/cmd-db.c
