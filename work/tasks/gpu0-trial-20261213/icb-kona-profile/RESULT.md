# EL Adreno 650 / ICB repair evidence, 13 Dec 2026

Verified the archived Kona MTP8250 driver from this project, the currently installed PEP, the actual board Device Tree and the live command database collected via the single diagnostic reboot. The reference MTP package is not a drop-in replacement: both binaries have the same 25 requested BCM names, including missing SN14/SN15, plus GEM NoC 0x9680000 instead of the board's 0x9100000.

Built an offline board route/resource profile. GPU configuration uses SN11 and CN0; GPU memory uses SH0, MC0 and ACV; PCIe0 adds SN12 and USB3 primary adds SN7/SN0. All listed addresses are validated against the live table. This checks identity and paths, not vote values, register programming, boot safety, or WDDM hardware initialization.

Decoded old PEP master/slave BCM link arrays and compared node membership against elish. SN15→SN11 matches the GEM/SNoC bridge exactly. SN14→SN12 overlaps the PCIe branch but the target also covers the modem path. The earlier bulk edits include SH2→SH5 and SN3→CO3: both target names exist in the live command database, but neither has a member in this board DTS, so equivalence cannot be inferred. Some other aliases match exactly; some are partial or not name-identical. Reusing the old binary is not justified.

This profile is useful for a board-specific provider and test gate. It intentionally has no writer, package installation or deployment path. Next prerequisite is the SM8250 vote/clock contract and a safe isolated hardware test; do not swap global PEP or AOP in the working installation based on this offline result. No tablet changes during this step.
