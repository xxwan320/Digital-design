"""Black-box checks. Run against the actual executable in isolated directories."""
import os
import random
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from assemble import assemble, word
from build import EXE, ROOT

SRC = ROOT/"mips_sc"/"src"
GOLD = """80000000 10 80010000
80000004 08 00000081
80000008 09 ffffffff
8000000c 0a 00000080
80000018 0b ffffff80
8000001c 0c 0000ff80
80000020 0d 00000080
80000024 0e 00008000
80000028 0f 00008081
8000002c 11 00008000
80000030 12 00000024
80000034 13 0fffffff
80000038 14 00000100
80000054 19 80000000
80000058 19 80000070
8000005c 1f 80000064
80000070 15 000000ff
80000064 02 00000001
"""


def sample(name="group1"):
    return (SRC/(name+".S")).read_text(encoding="utf8")


class TestTEMU(unittest.TestCase):
    def sim(self, program=None, commands="c\ninfo r", status=0, delay=True):
        if program is None:
            program = sample()
        code, data = assemble(program) if isinstance(program,str) else program
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"inst.bin").write_bytes(code)
            (root/"data.bin").write_bytes(data)
            cmd = [os.getenv("TEMU_EXE", str(EXE))] + ([] if delay else ["--no-delay"])
            p = subprocess.run(cmd, cwd=tmp, input=commands+"\nq\n", text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
            self.assertEqual(p.returncode,status,p.stdout)
            self.assertNotIn("runtime error:",p.stdout)
            self.out = p.stdout
            f = root/"golden_trace.txt"
            self.trace = f.read_bytes().decode("ascii") if f.exists() else ""
            self.reg = {r:int(v,16) for r,v in re.findall(r"\$(\w+)\s+0x([0-9a-f]{8})\s+-?\d+", self.out)}
            return self.out

    def test_group1_all_17(self):
        out=self.sim(commands="si 50\ninfo r\nx 2 $s0")
        expected="ori lui addu bne lw sw andi or xor addiu beq lb sb sll add srlv jalr".split()
        for op in expected:
            self.assertRegex(out, r" [0-9a-f]{8}  "+op+" ")
        self.assertIn("HIT GOOD TRAP at 0x80000068",out)
        self.assertIn("0x80010000: 0x0000ff80",out)
        self.assertIn("0x80010004: 0x12345678",out)
        self.assertEqual(self.reg["v0"],1)
        self.assertEqual(self.trace,GOLD)

    def test_course_logic(self):
        self.sim(sample("logic"))
        self.assertEqual(self.reg["t0"],0x1010)

    def test_course_mem(self):
        self.sim(sample("mem"),"c\ninfo r\nx 3 $s0")
        self.assertIn("0x80010000: 0xffeeddcc",self.out)
        self.assertIn("02 ffffffff",self.trace)
        self.assertEqual(self.reg["v0"],0x44556677)

    def test_independent_machine_words(self):
        # No assembler involved. ADD, SRLV and JALR with a nonempty delay slot.
        inst=[0x2408ffff,0x34090024,0x01095020,0x01285806,0x3c198000,0x37390024,
              0x0320f809,0x340c0003,0x340cdead,0x4a000000]
        self.sim((b"".join(map(word,inst)),b""))
        self.assertEqual([self.reg[r] for r in ("t2","t3","ra","t4")],[35,0xfffffff,0x80000020,3])

    def test_shift_low_five(self):
        rng=random.Random(4503)
        program,results=[],[]
        for n in [0,1,31,32,33,63,0xffffffff]+[rng.getrandbits(32) for _ in range(128)]:
            x=rng.getrandbits(32)
            program.extend([f"li $t0,{x}",f"li $t1,{n}","srlv $t2,$t0,$t1"])
            results.append(x>>(n&31))
        self.sim("\n".join(program))
        self.assertEqual([int(t[12:],16) for t in self.trace.splitlines() if t[9:11]=="0a"],results)

    def test_overflow(self):
        for x,y in ((2147483647,1),(-2147483648,-1)):
            self.sim(f"li $t0,{x}\nli $t1,{y}\nadd $t2,$t0,$t1",status=1)
            self.assertIn("signed overflow",self.out)
            self.assertEqual(len(self.trace.splitlines()),4)
            self.assertEqual(self.reg["pc"],0x80000010)

    def test_wrap_zero_and_repeated_write(self):
        self.sim("addiu $t0,$zero,-1\nori $zero,$t0,1\naddu $t1,$t0,$t0\naddiu $t0,$t0,1\nori $t0,$zero,0")
        self.assertEqual(self.reg["zero"],0)
        self.assertEqual(self.reg["t1"],0xfffffffe)
        self.assertEqual(self.trace.count("08 00000000"),2)
        self.assertNotIn(" 00 ",self.trace)

    def test_branch_and_slot(self):
        code="ori $t0,$0,3\nloop: addiu $t0,$t0,-1\nbne $t0,$zero,loop\naddiu $t1,$t1,1\nbeq $0,$t1,loop\nnop"
        self.sim(code)
        self.assertEqual(self.reg["t1"],3)
        self.sim(code,delay=False)
        self.assertEqual(self.reg["t1"],1)
        self.sim(delay=False)
        self.assertEqual(self.reg["ra"],0x80000060)
        self.assertEqual(self.reg["v0"],1)

    def test_step_break_and_resume(self):
        out=self.sim(commands="help\nsi\nsi 2\nb 0x80000060\nc\ninfo w\nsi\np $pc\nd 0\nc")
        for s in ("0x80000070 (","Breakpoint 0 hit","Deleted 0","HIT GOOD TRAP","80000008  2409ffff"):
            self.assertIn(s,out)
        self.assertEqual(self.trace,GOLD)

    def test_watchpoints(self):
        out=self.sim(commands="w $t2==128\nw *0x80010000\nc\ninfo w\nc\nc\nd 0\nd 1\ninfo w\nc")
        self.assertEqual(out.count("changed:"),3)
        for v in ("0x00000000 -> 0x00000001","0x00000080 -> 0x0000ff80","No watchpoints"):
            self.assertIn(v,out)
        self.assertEqual(self.trace,GOLD)

    def test_pool_and_reset(self):
        out=self.sim(commands="w $pc\n"*33+"d 5\nw $31\nsi\nreset\ninfo w\nc")
        self.assertIn("No free watchpoints",out)
        self.assertIn("Watchpoint 5: $31",out)
        self.assertIn("No watchpoints",out)
        self.assertEqual(self.trace,GOLD)

    def test_expr(self):
        cases={"-1 + 3 * (7 - 2)":14,"3 + 5 << 2":32,"~0 & 0xff":255,
               "1 || 1/0":1,"0 && *3":0,"!0 && 8==8":1,"*($s0+4)":0x12345678,
               "$pc-$0":0x80000004,"8/2/2":2,"1 ^ 3 | 4":6,"10%4":2,
               "1<2 && 2>=1 && 9!=3":1,"$31+$s8+$v1":0,"0xffffffff >> 31":1}
        out=self.sim(commands="si\n"+"\n".join("p "+s for s in cases))
        self.assertEqual(list(map(int,re.findall(r"0x[0-9a-f]+ \((\d+)\)",out))),list(cases.values()))

    def test_invalid_commands(self):
        out=self.sim(commands="p 1/0\np 1 << 32\np $bad\np (1\np *3\np 0x100000000\nsi -1\nx 2 0x8001fffc\nd 55\nc")
        self.assertEqual(out.count("Expression error"),6)
        self.assertIn("Bad address range",out)
        self.assertEqual(self.trace,GOLD)

    def test_memory_edges(self):
        self.sim("lui $s0,0x8002\nori $t1,$0,0xff\nsb $t1,-1($s0)\nlb $t0,-1($s0)\nlw $v0,-4($s0)")
        self.assertEqual((self.reg["t0"],self.reg["v0"]),(0xffffffff,0xff000000))
        for s in ("lw $2,1($0)","sw $2,-4($0)","lui $s0,0xa001\nlb $t0,0($s0)",".word 0xffffffff"):
            self.sim(s,status=1)
            self.assertIn("Fault",self.out)

    def test_bad_images(self):
        for pair in ((b"",b""),(b"bad",b""),(bytes(65540),b""),(bytes(4),bytes(65537))):
            self.sim(pair,status=2)

        # Explicit inst.bin must pair with the data in its own directory.
        code, data = assemble("lui $s0,0x8001\nlw $t1,4($s0)\n.data\n.word 0,0x12345678")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/"course images"
            folder.mkdir()
            (folder/"inst.bin").write_bytes(code)
            (folder/"data.bin").write_bytes(data)
            (root/"data.bin").write_bytes(word(0)+word(0xdeadbeef))
            def check_image(expected, *extra):
                result=subprocess.run([os.getenv("TEMU_EXE",str(EXE)),str(folder/"inst.bin"),*extra],
                                      cwd=root,input="c\nq\n",text=True,capture_output=True,timeout=10)
                self.assertEqual(result.returncode,0,result.stderr)
                lines=(root/"golden_trace.txt").read_text().splitlines()
                self.assertEqual(lines[-1],"80000004 09 "+expected)
            check_image("12345678")
            check_image("deadbeef","data.bin")
            (folder/"data.bin").unlink()
            check_image("00000000")

    def test_extra_ops(self):
        self.sim("""addi $t0,$0,-1
        sub $t1,$0,$t0
        slt $t2,$t0,$t1
        sllv $t3,$t2,$t1
        srav $t4,$t0,$t3
        sra $t5,$t4,31
        bltz $t5,ok
        nop
        .word 0xffffffff
        ok: bgez $zero,yes
        nop
        .word 0xffffffff
        yes: blez $zero,done
        nop
        .word 0xffffffff
        done: HIT_GOOD_TRAP""")
        self.assertEqual(self.reg["t3"],2)
        self.assertEqual(self.reg["t5"],0xffffffff)


if __name__ == "__main__":
    unittest.main(verbosity=2)
