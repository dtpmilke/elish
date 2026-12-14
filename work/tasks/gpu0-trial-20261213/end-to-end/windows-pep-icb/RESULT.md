# Windows integration build

ElishAdrenoPlatform.arm64.lib is a static WDK ARM64 library, not an INF or installable driver. It puts the vendor PEP check, native APSS DDR arbiter, and RPMh TCS transport in one build. WDK /analyze /W4 /WX passed on the PEP client. Source and host/target arbiter tests remain independent.

The vendor check binds only the exact EL PEP0 devnode using the normal KMDF query interface. It checks the exact v1 0x38 table and Count entry in the pinned, independently verified qcpep image. The two route queries use the literal names and argument pattern found in the pinned QCDX. The interface reference is released immediately. This does not submit a vote: the v1 callbacks at 0x45690 and 0x454e0 build/query route information, and the third at 0x33c0 is a stub. The current PEP does not initialize its ICB arbiter and the interface publishes no usable owner handoff or TCS slot reservation. It cannot be treated as a writer.

Do not deploy until there is a real platform owner with complete aggregate state and a safe rollback-verified way to test it. No new caller was loaded on EL, no memory registers were written and no reboot occurred. The public Xiaomi Pad 5 (nabu) graphics package is not the Pad 5 Pro (elish) BSP.
