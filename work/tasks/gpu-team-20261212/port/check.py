"""Compile and exercise the proposed change against the read-only engine."""

from pathlib import Path
import os
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "gpu-wddm-from-scratch-20261206" / "src"
FIRMWARE = HERE.parents[2] / "dev" / "d6-gpu" / "a650_gmu.bin"


def main():
    with tempfile.TemporaryDirectory(dir=HERE) as directory:
        build = Path(directory).resolve()
        if build.parent != HERE:
            raise RuntimeError("Invalid build directory")
        for name in ("a650_engine.c", "a650_engine.h"):
            (build / name).write_text((BASE / name).read_text(encoding="utf-8"),
                                      encoding="utf-8", newline="\n")
        environment = dict(os.environ, TEMP=str(build), TMP=str(build), TMPDIR=str(build))
        # --no-index applies a unified diff to the two staged files without a repo.
        subprocess.run(["git", "apply", "--no-index", HERE / "preflight.patch"],
                       cwd=build, env=environment, check=True)
        subprocess.run([
            "clang", "-std=c11", "-Wall", "-Wextra", "-Werror",
            "-Wno-unused-parameter", "-I", build, "-I", BASE,
            HERE / "test_port.c", build / "a650_engine.c", BASE / "a650_render.c",
            BASE / "a650_gmu_fw.c", BASE / "a6xx_hw.c", "-o", "test_port.exe",
        ], cwd=build, env=environment, check=True)
        subprocess.run([build / "test_port.exe", FIRMWARE], cwd=build, check=True)


if __name__ == "__main__":
    main()
