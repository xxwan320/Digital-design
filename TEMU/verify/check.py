"""Rebuild the group 1 images, check normal writeback and two independent faults."""
import argparse
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PY = sys.executable


def check(bindir, output):
    def tool(name):
        exe = name + (".bat" if os.name == "nt" else "")
        return str(bindir / exe) if bindir else exe

    if os.name == "nt":
        os.environ["PROCESSOR_ARCHITECTURE"] = "AMD64"
    with tempfile.TemporaryDirectory(prefix="temu_check_") as temp:
        wd = Path(temp)
        # Keep all generated files and the compiler away from active GUI sessions.
        shutil.copytree(ROOT / "temu", wd / "temu")
        for name in ("build.py", "assemble.py"):
            shutil.copyfile(ROOT / name, wd / name)
        shutil.copyfile(HERE / "tb_group1.sv", wd / "tb_group1.sv")
        subprocess.run([PY, "build.py"], cwd=wd, check=True)
        subprocess.run([PY, "assemble.py", ROOT / "mips_sc/src/group1.S"], cwd=wd, check=True)
        exe = wd / "build" / ("temu.exe" if os.name == "nt" else "temu")
        subprocess.run([exe], cwd=wd, input=b"c\nq\n", check=True)
        trace = wd / "golden_trace.txt"
        good = trace.read_bytes()
        rows = good.decode("ascii").splitlines()
        if len(rows) != 18 or not all(re.fullmatch(r"[0-9a-f]{8} (0[1-9a-f]|1[0-9a-f]) [0-9a-f]{8}", row) for row in rows):
            raise ValueError("Expected 18 valid writebacks")
        if rows[3] != "8000000c 0a 00000080":
            raise ValueError("Unexpected fourth writeback")
        for part, name, size in (("inst", "program", 124), ("data", "data", 8)):
            raw = (wd / (part + ".bin")).read_bytes()
            if len(raw) != size:
                raise ValueError("Unexpected image size")
            words = "".join("%08x\n" % w for w in struct.iter_unpack("<I", raw))
            (wd / (name + ".hex")).write_bytes(words.encode("ascii"))
        subprocess.run([tool("xvlog"), "--sv", "tb_group1.sv"], cwd=wd, check=True)
        subprocess.run([tool("xelab"), "tb_group1", "-s", "group1", "-debug", "typical"],
                       cwd=wd, check=True)
        for name, fault in (("normal", None), ("data_fault", "0a 00000081"), ("reg_fault", "2a 00000080")):
            if fault:
                changed = rows.copy()
                changed[3] = "8000000c " + fault
                trace.write_bytes(("\n".join(changed) + "\n").encode("ascii"))
                script = "run all\nquit\n"
            else:
                script = "log_wave -r /*\nopen_vcd group1.vcd\nlog_vcd /tb_group1/*\nrun all\nclose_vcd\nquit\n"
            (wd / "run.tcl").write_bytes(script.encode("ascii"))
            result = subprocess.run([tool("xsim"), "group1", "-tclbatch", "run.tcl",
                                     "-wdb", name + ".wdb", "-nolog"], cwd=wd,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            log = result.stdout.decode("utf8", "replace")
            expected = ("TRACE_MISMATCH index=3 pc=8000000c time_ns=110" if fault else
                        "GROUP1_PASS steps=27 writes=18 mem0=0000ff80 ra=80000064 s3=0fffffff")
            if expected not in log or (fault and "GROUP1_PASS" in log) or (
                    not fault and (result.returncode or "TRACE_MISMATCH" in log)):
                raise RuntimeError(name + "\n" + log)
            print(name, expected)
        trace.write_bytes(good)
        output.mkdir(exist_ok=True, parents=True)
        for name in ("program.hex", "data.hex", "golden_trace.txt", "group1.vcd", "normal.wdb"):
            shutil.copyfile(wd / name, output / ("group1.wdb" if name == "normal.wdb" else name))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, help="Vivado bin directory (default: search PATH)")
    options = parser.parse_args()
    check(options.bin.resolve() if options.bin else None, ROOT / "build/xsim")
