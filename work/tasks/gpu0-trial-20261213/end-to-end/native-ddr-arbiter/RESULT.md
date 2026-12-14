# EL APSS DDR arbiter core

ARM64 core with the adjacent host-rpmh transport. Computes MC0, SH0 and ACV using the verified board widths and vote units. A single owner's complete client snapshot is required. Sum average and max peak across clients with the verified shared EBI/LLCC paths, keep unrelated ACV bits, and retire only the updated client demand. Pending transactions are never replaced or replayed. Shadow clients commit only after TCS completion and cleanup. Display, sleep and wake requests are not owned or implemented; this is not a complete Windows PEP.

Host x64 test passed. Native Windows ARM64 test executable SHA-256 02B5055AE302D0EED7C5684EC0C7B2783EC0823355B4E806A49DB73A66F2CECD; it passed on the authenticated EL tablet. The program uses an in-memory controller model and unprivileged user mode; copied only to a unique temporary name and removed after execution. No test wrote actual registers or installed a driver. Source object SHA-256 7EE4F64DB142DFA87024A2BE46021ED9D14F2828A823845E5697E5269CBD95F9.

Deployment still requires integration into the Windows platform owner: a complete live client snapshot, exclusive Active TCS reservation and a controlled service-power lifetime, not direct coexistence with qcpep. The synthetic PASS does not certify silicon power, DDR, GPU acceleration, or suspend. Keep current drivers and boot setup intact.
