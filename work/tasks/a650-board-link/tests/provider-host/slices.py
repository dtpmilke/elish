"""Use unchanged consumer functions with host types, without the WDK."""
from pathlib import Path
import sys

def section(path, first, after):
    src = (Path("src") / path).read_text(encoding="utf-8")
    start = src.index(first)
    return src[start:src.index(after, start)]

cfg = section("elish_board_source.c", "static NTSTATUS PollConfig(", "static NTSTATUS BoardAcquireEntered(")
dma = section("a650_windows_io.c", "static int PollGpuVote(", "static NTSTATUS AllocateBootDma(")
assert dma.index("if (!GpuDmaReady(") < dma.index("if (ops->allocate_boot(")
assert dma.count("GpuDmaReady(") == 4
build = Path("build-offline.ps1").read_text()
assert "'elish_board_provider'" in build and "'ElishProviderInit','ElishProviderPnp'" in build
Path(sys.argv[1]).write_text(cfg + dma)
