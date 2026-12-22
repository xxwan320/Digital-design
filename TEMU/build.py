"""Build the course C core and run it from the TEMU directory."""
from pathlib import Path
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
EXE = ROOT / "build" / ("temu.exe" if os.name == "nt" else "temu")


def build():
    os.chdir(ROOT)
    cc = os.environ.get("CC") or shutil.which("gcc") or shutil.which("clang")
    if not cc and os.name == "nt":
        for drive in ("D:/Lab", "C:/Xilinx", "D:/Xilinx"):
            candidate = Path(drive) / "Vivado/2018.3/msys64/mingw64/bin/gcc.exe"
            if candidate.exists():
                cc = str(candidate)
                break
    if not cc:
        sys.exit("GCC or Clang required. Set CC to the compiler path.")
    EXE.parent.mkdir(exist_ok=True)
    env = os.environ.copy()
    env["PATH"] = str(Path(cc).parent) + os.pathsep + env["PATH"]
    inc = ["-Itemu/include" + d for d in ("", "/cpu", "/memory", "/monitor")]
    src = sorted(str(p) for p in Path("temu/src").rglob("*.c"))
    subprocess.run([cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-Wno-unused-parameter", *inc, *src, "-o", "build/"+EXE.name],
                   cwd=ROOT, env=env, check=True)


if __name__ == "__main__":
    os.chdir(ROOT)
    mode = sys.argv[1] if len(sys.argv) > 1 else "build"
    if mode not in ("gui", "test", "run", "build"):
        sys.exit("python build.py [gui|test|run|build]")
    # Reuse an up-to-date executable when another debugger is running.
    inputs = [Path(__file__), *Path("temu").rglob("*.c"), *Path("temu").rglob("*.h")]
    if mode == "build" or not EXE.exists() or any(p.stat().st_mtime_ns > EXE.stat().st_mtime_ns for p in inputs):
        build()
    if mode == "build":
        sys.exit(0)
    if mode in ("run", "gui") and not any(a != "--no-delay" for a in sys.argv[2:]) and not Path("inst.bin").exists():
        from assemble import save
        save(ROOT/"mips_sc"/"src"/"group1.S", ROOT, delay="--no-delay" not in sys.argv[2:])
    cmd = [str(EXE)] if mode == "run" else [sys.executable, mode+".py"]
    sys.exit(subprocess.call(cmd + sys.argv[2:]))
