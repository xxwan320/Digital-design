"""Two-pass assembler for the TEMU teaching subset, without external packages."""
from pathlib import Path
import argparse
import re
import struct

NAMES = "zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra".split()
BASE = 0x80000000
ALU = dict(add=32, addu=33, sub=34, slt=42, **{"and":36, "or":37, "xor":38})
SHIFTS = dict(sllv=4, srlv=6, srav=7)
IMM = dict(addi=8, addiu=9, andi=12, ori=13)
MEM = dict(lb=32, lw=35, sb=40, sw=43)


def bounded(x, lo, hi):
    if not lo <= x <= hi:
        raise ValueError("out of range: %s" % x)
    return x


def reg(s):
    if not s.startswith("$"):
        raise ValueError("expected register " + s)
    s = s[1:]
    if s.isdecimal():
        return bounded(int(s), 0, 31)
    return 30 if s == "s8" else NAMES.index(s)


def word(x):
    return struct.pack("<I", bounded(x, -2**31, 2**32-1) & 0xffffffff)


def encode(op, args, pc, labels):
    def num(s):
        return labels[s] if s in labels else int(s, 0)

    def imm(x):
        return bounded(x, -32768, 32767) & 65535

    def disp(s):
        return imm((labels[s]-pc-4)//4 if s in labels else num(s))

    if op == ".word":
        return b"".join(word(num(a)) for a in args)
    if not args and op in ("nop", "hit_good_trap"):
        return word(0 if op == "nop" else 0x4a000000)
    if op == "li":
        t, val = args
        t = reg(t)
        x = bounded(num(val), -2**31, 2**32-1) & 0xffffffff
        return word(15<<26 | t<<16 | x>>16) + word(13<<26 | t<<21 | t<<16 | x&65535)
    if op in ALU:
        d,s,t = map(reg,args)
        return word(s<<21 | t<<16 | d<<11 | ALU[op])
    if op in SHIFTS:
        d,t,s = map(reg,args)
        return word(s<<21 | t<<16 | d<<11 | SHIFTS[op])
    if op in ("sll", "sra"):
        d,t,n = args
        return word(reg(t)<<16 | reg(d)<<11 | bounded(num(n),0,31)<<6 | (3 if op=="sra" else 0))
    if op == "jalr":
        d,s = map(reg, ["$ra"]+args if len(args)==1 else args)
        return word(s<<21 | d<<11 | 9)
    if op == "lui":
        t,n = args
        return word(15<<26 | reg(t)<<16 | bounded(num(n),0,65535))
    if op in IMM:
        t,s,n = args
        x = imm(num(n)) if op.startswith("add") else bounded(num(n),0,65535)
        return word(IMM[op]<<26 | reg(s)<<21 | reg(t)<<16 | x)
    if op in MEM:
        t,n,s = args
        return word(MEM[op]<<26 | reg(s)<<21 | reg(t)<<16 | imm(num(n)))
    if op in ("beq","bne"):
        s,t,label = args
        return word((4 if op=="beq" else 5)<<26 | reg(s)<<21 | reg(t)<<16 | disp(label))
    if op in ("bgez","bltz","blez"):
        s,label = args
        return word((6 if op=="blez" else 1)<<26 | reg(s)<<21 | (op=="bgez")<<16 | disp(label))
    raise ValueError("unsupported instruction: "+op)


def has_delay_slot(raw):
    # Check the last emitted word, including a branch encoded with .word.
    x = int.from_bytes(raw[-4:], "little")
    op = x >> 26
    return (op in (4, 5, 6) or (op == 1 and (x >> 16 & 31) in (0, 1))
            or (op == 0 and x & 63 == 9))


def assemble(source, delay=True):
    seg = 0
    loc = [BASE, BASE+65536]
    labels, lines, data_labels = {}, [], set()
    for i, raw in enumerate(source.splitlines(), 1):
        s = raw.split("#",1)[0].strip().lower()
        if ":" in s:
            label, s = s.split(":",1)
            if not re.fullmatch(r"[a-z_.$][\w.$]*",label) or label in labels:
                raise ValueError(f"line {i}: invalid or duplicate label")
            labels[label] = loc[seg]
            if seg:
                data_labels.add(label)
        if not s.strip():
            continue
        op, *rest = s.strip().split(None, 1)
        operands = rest[0] if rest else ""
        if op in (".set",".globl",".global"):
            continue
        if op in (".text",".data"):
            seg = int(op==".data")
            if operands:
                raise ValueError(f"line {i}: {op} is fixed at 0x{BASE+seg*65536:08x}, omit the address")
            continue
        if op in MEM:
            match = re.fullmatch(r"(\$\w+)\s*,\s*([^,\s()]+)\s*\(\s*(\$\w+)\s*\)", operands)
            if not match:
                raise ValueError(f"line {i}: expected {op} $rt, offset($base)")
            args = list(match.groups())
        else:
            args = [v.strip() for v in operands.split(",")] if operands else []
            if op == ".word" and (not args or not all(args)):
                raise ValueError(f"line {i}: .word requires a value for each entry")
        lines.append((i,seg,loc[seg],op,args))
        loc[seg] += 4 * (len(args) if op==".word" else 2 if op=="li" else 1)
    out = [bytearray(),bytearray()]
    for i,seg,pc,op,args in lines:
        try:
            if op in ("beq","bne","bltz","bgez","blez") and args and args[-1] in data_labels:
                raise ValueError(f"branch to data label {args[-1]}")
            encoded = encode(op,args,pc,labels)
            if delay and seg == 0 and op == "li" and len(encoded) > 4 and has_delay_slot(out[0]):
                raise ValueError("li expands to two instructions in a delay slot")
            out[seg].extend(encoded)
        except ValueError as e:
            raise ValueError(f"line {i}: {e}") from e
    if not out[0] or max(map(len,out)) > 65536:
        raise ValueError("empty text or segment larger than 64 KiB")
    return out


def save(path, out, delay=True):
    try:
        code,data = assemble(Path(path).read_text(encoding="utf-8-sig"), delay=delay)
    except ValueError as e:
        raise ValueError(f"{path}: {e}") from e
    out.mkdir(exist_ok=True, parents=True)
    (out/"inst.bin").write_bytes(code)
    (out/"data.bin").write_bytes(data)
    return len(code)//4, len(data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source")
    cli.add_argument("--out", type=Path, default=Path("."))
    cli.add_argument("--no-delay", action="store_true")
    a = cli.parse_args()
    try:
        print("%d instructions, %d data bytes" % save(a.source,a.out,delay=not a.no_delay))
    except (ValueError, OSError) as e:
        cli.error(str(e))
