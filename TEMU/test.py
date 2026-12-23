"""Black-box checks. Run against the actual executable in isolated directories."""
import os
import random
import sys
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
        code, data = assemble(program, delay=delay) if isinstance(program,str) else program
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


    def test_segment_addresses(self):
        for directive in (".text 0x80000010", ".data 0x80010010"):
            with self.assertRaisesRegex(ValueError, "line 2: .*fixed"):
                assemble("nop\n" + directive)
        self.assertEqual(assemble(".text\nnop\n.data\n.word 1"), [word(0),word(1)])

    def test_delay_pseudo(self):
        for branch in ("beq $0,$0,end","bne $0,$0,end","jalr $ra,$t0",
                       "bltz $0,end","bgez $0,end","blez $0,end",".word 0x10000002"):
            with self.assertRaisesRegex(ValueError, "delay slot"):
                assemble(branch+"\n# slot\n.data\n.word 0\n.text\nslot: li $t0,1\nend: nop")
        self.sim("li $t0,0x12345678\nbeq $0,$0,end\nnop\nend: hit_good_trap")
        self.assertEqual(self.reg["t0"],0x12345678)

    def test_no_delay_pseudo(self):
        src="beq $0,$0,end\nli $t0,0x12345678\nend: hit_good_trap"
        self.sim(src, delay=False)
        self.assertEqual(self.reg["t0"],0)
        self.sim(src.replace("beq","bne"), delay=False)
        self.assertEqual(self.reg["t0"],0x12345678)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"example.S"
            path.write_text(src)
            cmd=[sys.executable,str(ROOT/"assemble.py"),str(path),"--out",tmp]
            bad=subprocess.run(cmd,capture_output=True,text=True)
            self.assertNotEqual(bad.returncode,0)
            self.assertIn("example.S: line 2",bad.stderr)
            subprocess.run(cmd+["--no-delay"],check=True,capture_output=True)

    def test_branch_target_section(self):
        for op in ("beq $0,$0","bne $0,$0","bltz $0","bgez $0","blez $0"):
            with self.assertRaisesRegex(ValueError,"data label"):
                assemble(op+",obj\nnop\n.data\nobj: .word 1")
        self.sim("beq $0,$0,16383\nnop",status=1)
        self.assertIn("invalid instruction address",self.out)

    def test_memory_syntax(self):
        for op in ("lw","sw","lb","sb"):
            for arg in ("4($t1","4$t1)","4(($t1))","4($t1))","4,$t1","4($t1) extra"):
                with self.assertRaisesRegex(ValueError,"offset"):
                    assemble(op+" $t0,"+arg)
            self.assertEqual(assemble(op+" $t0,\t-4 ( $t1 )")[0][:2],b"\xfc\xff")

    def test_word_list(self):
        for arg in (""," # comment", " 1,", " 1,,2"):
            with self.assertRaisesRegex(ValueError,"line 2"):
                assemble("nop\n.word"+arg)
        self.assertEqual(assemble("nop\n.data\n.word 0,-1,0x12345678")[1],
                         word(0)+word(-1)+word(0x12345678))

    def test_parallel_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"inst.bin").write_bytes(word(0x25080001)*2221+word(0x4a000000))
            cmd=[os.getenv("TEMU_EXE",str(EXE))]
            def read(proc):
                lines=[]
                for line in proc.stdout:
                    if line.strip()=="@ready":
                        return "".join(lines)
                    lines.append(line)
                self.fail("backend exited: "+"".join(lines))
            with subprocess.Popen(cmd,cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                  env=dict(os.environ,TEMU_PIPE="1"),text=True) as first:
                try:
                    self.assertIn("Trace: golden_trace.txt",read(first))
                    first.stdin.write("run 2220\n")
                    first.stdin.flush()
                    read(first)
                    trace=root/"golden_trace.txt"
                    original=trace.read_bytes()
                    self.assertEqual(len(original),46620)
                    run=subprocess.run(cmd,cwd=root,input="si 2\nreset\nsi\nq\n",
                                       capture_output=True,text=True,check=True,timeout=10)
                    self.assertEqual(run.stdout.count("Trace: golden_trace_1.txt"),2)
                    self.assertEqual((root/"golden_trace_1.txt").read_bytes(),original[:21])
                    self.assertEqual(trace.read_bytes(),original)
                finally:
                    if first.poll() is None:
                        first.stdin.write("q\n")
                        first.stdin.flush()
            self.assertEqual(first.returncode,0)
            subprocess.run(cmd,cwd=root,input="si\nq\n",capture_output=True,text=True,check=True)
            self.assertEqual(trace.read_bytes(),original[:21])

    def test_group1_modes(self):
        # Fixed machine image covers the 17 operations independently of encode().
        words = [
            0x3c108001,0x34080081,0x2409ffff,0x01095020,0xae0a0000,0xa2090001,
            0x820b0000,0x8e0c0000,0x318d00ff,0x000d7200,0x01c87825,0x01e88826,
            0x34120024,0x02499806,0x014da021,0x162e0003,0,0x114d0003,0,
            0x3402dead,0x4a000000,0x3c198000,0x37390070,0x0320f809,0,
            0x34020001,0x4a000000,0,0x0289a820,0x03e00009,0]
        image=(b"".join(map(word,words)),word(0)+word(0x12345678))
        for delay,steps,link in ((True,27,"80000064"),(False,25,"80000060")):
            self.assertEqual(tuple(assemble(sample(),delay=delay)),image)
            self.sim(image,commands="c\nstate",delay=delay)
            self.assertIn(f"2 {steps} 80000068 31",self.out)
            self.assertEqual(self.trace,GOLD.replace("1f 80000064","1f "+link))


class TestGUI(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        try:
            import gui
        except ImportError as e:
            self.skipTest(str(e))
        try:
            root=gui.tk.Tk()
        except gui.tk.TclError as e:
            self.skipTest(str(e))
        root.withdraw()
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.gui=gui
        self.patch=patch
        env=patch.multiple(gui,ROOT=self.folder,EXE=Path(os.getenv("TEMU_EXE",str(EXE))).resolve())
        env.start()
        self.addCleanup(env.stop)
        self.write(sample())
        errors=patch("gui.messagebox.showerror")
        self.error=errors.start()
        self.addCleanup(errors.stop)
        self.app=gui.Debugger(root,[])
        self.addCleanup(self.app.close)
        self.assertIsNotNone(self.app.session,self.error.call_args)

    def write(self,src):
        for n,data in zip(("inst.bin","data.bin"),assemble(src)):
            (self.folder/n).write_bytes(data)

    def load(self,path):
        with self.patch("gui.filedialog.askopenfilename",return_value=str(path)):
            self.app.load()

    def check_pc(self):
        a=self.app
        active=[a.code.item(k,"values")[0] for k in a.code.get_children()
                if "live" in a.code.item(k,"tags")]
        self.assertEqual(active,["%08x"%a.pc])

    def test_scroll_and_break(self):
        from types import SimpleNamespace
        a=self.app
        for length in (79,80,81,101,4096):
            self.write("addiu $t0,$t0,1\n"*(length-1)+"hit_good_trap")
            a.command("reset")
            self.check_pc()
            if length==101:
                for _ in range(100):
                    a.step.invoke()
                    self.check_pc()
                expected="".join(f"{0x80000000+4*i:08x} 08 {i+1:08x}\n" for i in range(100))
                self.assertEqual(a.session.trace.read_bytes(),expected.encode())
            else:
                a.command("si 11")
                self.check_pc()
                a.command(f"si {length-12}")
                self.check_pc()
        a.command("reset")
        a.command("si 11")
        with self.patch.object(a.code,"identify_row",return_value="11"):
            a.break_at(SimpleNamespace(y=3))
        a.play.invoke()
        self.assertEqual(a.pc,0x8000003c)
        a.step.invoke()
        self.assertEqual(a.pc,0x80000040)
        self.check_pc()

    def test_load_recovery_export(self):
        a=self.app
        source=self.folder/"test.S"
        source.write_text("addiu $t0,$t0,1\n"*250+"hit_good_trap")
        self.load(source)
        a.command("si 210")
        old=a.session
        bad=self.folder/"invalid.bin"
        bad.write_bytes(b"x")
        self.load(bad)
        self.error.assert_called_once()
        self.assertIs(a.session,old)
        self.assertEqual(a.name,source.name)
        a.step.invoke()
        self.assertEqual(a.pc,0x80000000+4*211)
        self.assertEqual(len(a.trace.get_children()),200)
        self.assertEqual(a.trace.item("11","values")[0],"8000002c")
        dest=self.folder/"export.txt"
        with self.patch("gui.filedialog.asksaveasfilename",return_value=str(dest)):
            a.export()
        self.assertEqual(dest.read_bytes(),old.trace.read_bytes())
        self.assertEqual(len(dest.read_bytes()),211*21)
        source.write_text("nop\n.word")
        self.load(source)
        self.assertEqual(self.error.call_count,2)
        self.assertIs(a.session,old)
        a.command("reset")
        self.assertFalse(a.trace.get_children())
        a.step.invoke()
        self.assertEqual(a.regs[8][1],"0x00000001")
        self.load(self.folder/"inst.bin")
        self.assertIsNot(a.session,old)
        self.assertIsNotNone(old.proc.poll())
        self.assertEqual(a.pc,0x80000000)

    def test_gui_debug(self):
        a=self.app
        a.command("si 4")
        a.expr.delete(0,"end")
        a.expr.insert(0,"*0x80010000")
        a.watch.invoke()
        for pc in (0x80000014,0x80000018):
            a.play.invoke()
            self.assertEqual(a.pc,pc)
        self.assertIn("0000ff80",a.mem.item("0","values")[1])
        a.command("d 0")
        a.command("b 0x8000005c")
        a.play.invoke()
        a.step.invoke()
        self.assertEqual(a.regs[31][1],"0x80000064")
        a.command("d 0")
        a.play.invoke()
        self.assertEqual(a.session.trace.read_bytes(),GOLD.encode())
        self.assertFalse(a.points.get_children())
        self.error.assert_not_called()

        # Reproduce the combined watch/break sequence with the same GUI session.
        a.command("reset")
        a.command("w *0x80010000")
        a.command("b 0x8000005c")
        for count,pc in ((5,0x80000014),(6,0x80000018),(21,0x8000005c)):
            a.command("run 100")
            self.assertEqual(a.pc,pc)
            self.assertEqual(int(a.session.ask("state").split()[1]),count)
        self.assertEqual(len(a.points.get_children()),2)
        self.assertEqual(a.regs[31][1],"0x00000000")
        self.assertEqual(a.regs[25][1],"0x80000070")
        self.assertEqual([a.mem.item(str(i),"values")[1] for i in (0,1)],
                         ["0x0000ff80","0x12345678"])
        self.assertEqual(len(a.trace.get_children()),15)
        self.assertEqual(a.session.trace.read_text().splitlines(),GOLD.splitlines()[:15])
        a.step.invoke()
        self.assertEqual(a.pc,0x80000060)
        self.assertEqual(a.regs[31][1],"0x80000064")
        a.play.invoke()
        self.assertEqual(a.pc,0x80000068)
        self.assertEqual(int(a.session.ask("state").split()[1]),27)
        self.assertEqual(a.session.trace.read_bytes(),GOLD.encode())
        self.error.assert_not_called()

    def test_gui_mode_and_isolation(self):
        a=self.app
        source=self.folder/"slot.S"
        source.write_text("beq $0,$0,end\nli $t0,1\nend: hit_good_trap")
        self.load(source)
        self.error.assert_called_once()
        a.start(["--no-delay"])
        a.command("si 4")
        other=self.gui.Backend([])
        try:
            other.ask("si 2")
            before=other.trace.read_bytes()
            self.assertNotEqual(other.trace,a.session.trace)
            with self.patch("gui.filedialog.asksaveasfilename",return_value=str(other.trace)):
                a.export()
            self.assertEqual(self.error.call_count,2)
            self.assertEqual(other.trace.read_bytes(),before)
            self.load(source)
            self.assertEqual(a.name,source.name)
            a.play.invoke()
            self.assertEqual(a.state,2)
            self.assertEqual(a.session.trace.read_bytes(),b"")
            self.assertEqual(other.trace.read_bytes(),before)
        finally:
            other.close()



if __name__ == "__main__":
    unittest.main(verbosity=2)
