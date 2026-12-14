# Isolated native Adreno bandwidth module

a650_bw.c builds two SM8250 GPU configuration votes, SN11 and CN0, from
board-matched metadata; it preserves the three DDR vote resources MC0, SH0
and ACV from the authenticated archived packet. It does not include PCIe or
USB resources, publish a GMU packet, touch MMIO, or alter the global PEP.
The existing driver package is unchanged.

The two options intentionally have EXPERIMENT in their names. Archived
Windows HFI used CNOC mask 1; the archived packet's ACK does not certify
the reduced table or the wait behavior. In Xiaomi's archived Android code,
gmu_bus_vote_init zero-initializes usecases, and tcs_cmd_query_list_gen
sets commit in the payload but never sets cmd.wait. This yields wait mask
0 on that source path; it is not proof of the Windows firmware contract.
Use neither experimentally until the actual firmware transport and CX/GX
owner are qualified. No selection is silently made.

Build and compare: run build.ps1 from this directory. It pins both live
and archived fixture hashes through the existing parser. Two 160-DWORD
byte-for-byte comparisons plus eight rejected cases passed on x64, and
the object compiled as COFF ARM64 with -Wall -Wextra -Werror. On failure
the output stays unchanged. ARM64 object SHA-256:
0B01AFD947AD33B1C84CE61513ED6035E331EC4F2232BC892FDE2F3B0F457AE8.

Live new evidence: stock Android KGSL reports Adreno650v3. No new boot,
driver install or Android setting changes occurred. Full Windows startup
remains blocked by a board-correct authorized owner for bus/clock/power
and its real GMU mapping. This code is an isolated component, not a
signed driver or a hardware fix.
