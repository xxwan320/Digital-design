"""Tk debugger. All decoding, execution and expressions go through the C monitor."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from build import ROOT, EXE
from assemble import save

NAVY, INK, SUB = "#13283e", "#193149", "#53697d"
TEAL, ICE, BG = "#00796e", "#d6f5ed", "#e8eef3"
FONT = "Microsoft YaHei UI" if os.name == "nt" else "sans-serif"
MONO = "Consolas" if os.name == "nt" else "monospace"
TRACE_NAME = r"golden_trace(?:_[0-9]+)?\.txt"


class Backend:
    def __init__(self, args):
        self.proc = subprocess.Popen([str(EXE),*args], cwd=ROOT, text=True, encoding="utf8",
            errors="replace", stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            env=dict(os.environ, TEMU_PIPE="1"))
        try:
            self.banner = self.read()
            name = re.search(r"^Trace: (" + TRACE_NAME + r")$", self.banner, re.M)
            if not name:
                raise RuntimeError("Missing trace path")
            self.trace = ROOT / name[1]
        except Exception:
            self.close()
            raise

    def read(self):
        lines=[]
        for line in self.proc.stdout:
            if line.rstrip()=="@ready":
                return "".join(lines).strip()
            lines.append(line)
        raise RuntimeError("".join(lines) or "TEMU stopped")

    def ask_many(self, *commands):
        # Each piped request produces exactly one @ready delimiter.
        for cmd in commands:
            if "\n" in cmd or "\r" in cmd or len(cmd.encode("utf8")) > 1900:
                raise ValueError("Invalid command length")
        self.proc.stdin.write("\n".join(commands)+"\n")
        self.proc.stdin.flush()
        return [self.read() for _ in commands]

    def ask(self, s):
        try:
            return self.ask_many(s)[0]
        except ValueError as exc:
            return str(exc)

    def close(self):
        try:
            if self.proc.poll() is None:
                self.proc.stdin.write("q\n")
                self.proc.stdin.flush()
            self.proc.wait(timeout=3)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()
            self.proc.wait()
        finally:
            # On failed image loads the child may exit before reading q.
            try:
                self.proc.stdin.close()
            except OSError:
                pass
            self.proc.stdout.close()


def label(parent, text, fg=INK, size=14, bold=False, mono=False):
    return tk.Label(parent, text=text, bg=parent["bg"], fg=fg,
                    font=(MONO if mono else FONT,-size,"bold" if bold else "normal"))


def button(parent, title, fn, active=False):
    obj=tk.Button(parent,text=title,command=fn,font=(FONT,-14,"bold"),relief="flat",
                  cursor="hand2",bd=0,padx=13,pady=6,bg=TEAL if active else "#e5edf4",
                  fg="white" if active else INK,activebackground=ICE,activeforeground=INK)
    obj.pack(side="left",padx=(0,7))
    return obj


def entry(parent, value, w=16):
    ent=tk.Entry(parent,relief="flat",font=(MONO,-16),bg="#f0f5f9",fg=INK,width=w)
    ent.insert(0,value)
    ent.pack(side="left",padx=(0,7),fill="x",expand=True,ipady=5)
    return ent


def panel(parent, row, col, title, hint=""):
    box=tk.Frame(parent,bg="white")
    box.grid(row=row,column=col,sticky="nsew",padx=5,pady=5)
    bar=tk.Frame(box,bg="white")
    bar.pack(fill="x",padx=12,pady=8)
    label(bar,title,INK,16,True).pack(side="left")
    small=label(bar,hint,SUB,13)
    small.pack(side="right")
    return box,small


def table(parent, cols, h=10):
    frame=tk.Frame(parent,bg="white")
    frame.pack(fill="both",expand=True)
    tree=ttk.Treeview(frame,columns=[k for k,_ in cols],show="headings",height=h,selectmode="browse")
    for name,width in cols:
        tree.column(name,width=width,minwidth=35,anchor="w")
        tree.heading(name,text=name,anchor="w")
    scroll=ttk.Scrollbar(frame,orient="vertical",command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    tree.pack(fill="both",expand=True)
    tree.tag_configure("odd",background="#f5f8fb")
    tree.tag_configure("live",background=ICE,foreground="#00564f",font=(MONO,-15,"bold"))
    tree.tag_configure("break",background="#ffe2ce",foreground="#963b10")
    return tree


def rows(tree, items, active=(), points=(), first=0):
    # Keys are either window offsets or absolute trace record numbers.
    old = getattr(tree, "_rows", {})
    current = {}
    for i, item in enumerate(items):
        tag = "live" if i in active else "break" if i in points else "odd" if (i+first)%2 else "even"
        current[str(first+i)] = (tuple(item), tag)
    obsolete = old.keys() - current.keys()
    if obsolete:
        tree.delete(*obsolete)
    for pos, (key, (values, tag)) in enumerate(current.items()):
        if key not in old:
            tree.insert("", pos, iid=key, values=values, tags=(tag,))
        elif old[key] != (values, tag):
            tree.item(key, values=values, tags=(tag,))
    tree._rows = current


class Debugger:
    def __init__(self, root, args):
        self.root=root
        self.args=args
        self.running=False
        self.session=None
        self.images=None
        self.regs=[]
        self.name=next((Path(s).name for s in args if not s.startswith("--")), "inst.bin")
        self.ticks=0
        root.title("TEMU    /    MiniMIPS32 Lite    ·    第 1 组")
        root.geometry(f"{min(1480,root.winfo_screenwidth()-42)}x{min(934,root.winfo_screenheight()-105)}")
        root.minsize(1100,665)
        root.configure(bg=BG)
        style=ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview",font=(MONO,-15),foreground=INK,background="white",
                        rowheight=25,borderwidth=0,fieldbackground="white")
        style.configure("Treeview.Heading",font=(FONT,-13,"bold"),background="#eaf0f6",foreground=SUB,
                        relief="flat",padding=(6,4))
        style.map("Treeview",background=[("selected","#c4def9")],foreground=[("selected",INK)])
        top=tk.Frame(root,bg=NAVY)
        top.pack(fill="x")
        label(top,"TEMU", "#6ce5ca",23,True,True).pack(side="left",padx=(20,10),pady=11)
        label(top,"MiniMIPS32 Lite   /   第一组", "white",16,True).pack(side="left")
        self.head=label(top,"","#e1edf7",16,True,True)
        self.head.pack(side="right",padx=20)
        bar=tk.Frame(root,bg="white")
        bar.pack(fill="x",ipady=8)
        tk.Frame(bar,width=16,bg="white").pack(side="left")
        button(bar,"载入程序",self.load)
        button(bar,"复位",lambda:self.command("reset"))
        self.step=button(bar,"单步   F7",lambda:self.command("si"))
        self.play=button(bar,"继续   F5",self.toggle,True)
        button(bar,"导出轨迹",self.export)
        self.status=label(bar,"",TEAL,15,True)
        self.status.pack(side="right",padx=16)
        grid=tk.Frame(root,bg=BG)
        grid.pack(fill="both",expand=True,padx=8,pady=8)
        for col,w in enumerate((39,33,28)):
            grid.columnconfigure(col,weight=w,uniform="col")
        grid.rowconfigure(0,weight=7,uniform="row")
        grid.rowconfigure(1,weight=3,uniform="row")
        box,self.caption=panel(grid,0,0,"反汇编","双击设置断点")
        self.code=table(box,[("PC",92),("机器码",95),("指令",250)])
        self.code.bind("<Double-1>",self.break_at)
        box,_=panel(grid,0,1,"通用寄存器","十六进制 · 变化值高亮")
        self.registers=[]
        for title in ("R0 – R15","R16 – R31"):
            side=tk.Frame(box,bg="white")
            side.pack(side="left",expand=True,fill="both")
            self.registers.append(table(side,[(title,78),("数值",100)]))
        box,self.total=panel(grid,0,2,"Golden Trace")
        self.trace=table(box,[("写回 PC",100),("编号",56),("写入值",105)])
        box,_=panel(grid,1,0,"调试控制台","输入 help 查看命令")
        line=tk.Frame(box,bg="white")
        line.pack(fill="x",side="bottom",padx=10,pady=8)
        self.input=entry(line,"")
        button(line,"执行",self.submit,True)
        self.input.bind("<Return>",lambda e:self.submit())
        self.console=tk.Text(box,relief="flat",height=2,width=30,bg=NAVY,fg="#d6e7f5",
                             wrap="word",padx=10,pady=6,spacing3=2,font=(MONO,-15),state="disabled")
        self.console.pack(fill="both",expand=True)
        self.console.tag_configure("cmd",foreground="#75edd0")
        box,_=panel(grid,1,1,"表达式与监视点","双击删除")
        line=tk.Frame(box,bg="white")
        line.pack(fill="x",padx=10,pady=(0,8))
        self.expr=entry(line,"$t2 == 0x80")
        button(line,"求值",lambda:self.command("p "+self.expr.get()))
        self.watch=button(line,"监视",lambda:self.command("w "+self.expr.get()),True)
        self.points=table(box,[("ID",36),("类型",65),("当前值",100),("表达式",118)],3)
        self.points.bind("<Double-1>",self.remove)
        box,_=panel(grid,1,2,"内存","小端 · 32 位")
        line=tk.Frame(box,bg="white")
        line.pack(fill="x",padx=10,pady=(0,8))
        self.addr=entry(line,"0x80010000")
        button(line,"读取",self.memory)
        self.addr.bind("<Return>",lambda e:self.memory())
        self.mem=table(box,[("地址",100),("字数据",100)],4)
        root.bind("<F5>",lambda e:self.toggle())
        root.bind("<F7>",lambda e:self.command("si"))
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.start()

    def log(self, text, tag=""):
        if not text: return
        self.console.configure(state="normal")
        self.console.insert("end",text+"\n",tag)
        self.console.see("end")
        self.console.configure(state="disabled")

    def start(self, args=None, name=None, images=None):
        self.stop()
        args = self.args if args is None else args
        try:
            candidate = Backend(args)
        except (RuntimeError, OSError) as e:
            if images:
                images.cleanup()
            messagebox.showerror("加载失败", str(e))
            if self.session:
                self.refresh()
            else:
                self.status.configure(text="请选择有效程序")
            return
        old, old_images = self.session, self.images
        self.session, self.images = candidate, images
        self.args, self.name = args, name or self.name
        if old:
            old.close()
        if old_images:
            old_images.cleanup()
        self.log(candidate.banner)
        self.regs = []
        self.refresh()

    def load(self):
        self.stop()
        f = filedialog.askopenfilename(filetypes=[("MIPS","*.S *.s *.bin"),("All","*")])
        if not f:
            if self.session:
                self.refresh()
            return
        p = Path(f)
        args = ["--no-delay"] if "--no-delay" in self.args else []
        images = None
        if p.suffix.lower() == ".bin":
            data = p.with_name("data.bin")
            args.append(str(p))
            if data.exists():
                args.append(str(data))
        else:
            try:
                images = tempfile.TemporaryDirectory()
                out = Path(images.name)
                save(p, out, delay="--no-delay" not in args)
                args.extend(str(out / n) for n in ("inst.bin","data.bin"))
            except (ValueError, OSError) as e:
                if images:
                    images.cleanup()
                messagebox.showerror("汇编失败", str(e))
                if self.session:
                    self.refresh()
                return
        self.start(args, p.name, images)

    def export(self):
        if not self.session:
            return
        self.stop()
        self.refresh()
        path = filedialog.asksaveasfilename(initialfile="export.txt", defaultextension=".txt")
        if not path:
            return
        dest = Path(path).resolve()
        if dest.parent == ROOT.resolve() and re.fullmatch(TRACE_NAME, dest.name, re.I):
            messagebox.showerror("导出失败", "请选择不会覆盖会话轨迹的文件名")
            return
        try:
            shutil.copyfile(self.session.trace, dest)
            self.log("Saved "+dest.name)
        except OSError as e:
            messagebox.showerror("导出失败", str(e))

    def memory(self, data=None):
        if not self.session: return
        if data is None:
            data=self.session.ask("x 8 "+self.addr.get())
        rows(self.mem,[s.split(": ") for s in data.splitlines() if s.startswith("0x")])
        if not data.startswith("0x"): self.log(data)

    def refresh(self):
        ask=self.session.ask
        state,n,pc,size=ask("state").split()
        self.state=int(state)
        self.pc=int(pc,16)
        self.head.configure(text=f"PC  0x{pc}      /      {n} instr")
        self.status.configure(text=("运行中" if self.running else ("已暂停","运行中","已结束","异常")[self.state])+
                              "    /    "+self.name,fg="#ae3917" if self.state==3 else TEAL)
        idx=(self.pc-0x80000000)//4
        offset=max(0,min(idx-7,int(size)-80))
        addr = self.addr.get()
        valid = len(addr.encode("utf8")) < 1890 and not any(c in addr for c in "\r\n")
        watch, listing, registers, memory = self.session.ask_many(
            "info w", f"dis 80 {0x80000000+4*offset}", "info r", "x 8 "+(addr if valid else "0"))
        watches=[s.split(maxsplit=3) for s in watch.splitlines() if s and s[0].isdigit()]
        rows(self.points,watches)
        breaks={int(w[2],16) for w in watches if w[1]=="break"}
        code=listing.splitlines()
        rows(self.code,[s.split(maxsplit=2) for s in code],{idx-offset},
             {(v-0x80000000)//4-offset for v in breaks})
        if 0<=idx-offset<len(code):
            self.code.yview_moveto(max(0,idx-offset-7)/len(code))
            self.code.see(str(idx-offset))
        vals=[s.split()[:2] for s in registers.splitlines()][:32]
        changed={i for i,(a,b) in enumerate(zip(vals,self.regs)) if a!=b}
        self.regs=vals
        for start,view in zip((0,16), self.registers):
            rows(view,vals[start:start+16],{i-start for i in changed})
        with self.session.trace.open("rb") as f:
            length=f.seek(0,2)
            f.seek(max(0,length-21*200))
            records=[s.decode().split() for s in f]
        self.total.configure(text=f"{length//21} 条写回")
        rows(self.trace,records,[len(records)-1],first=length//21-len(records))
        self.trace.yview_moveto(1)
        self.memory(memory if valid else "Invalid address expression")

    def break_at(self,e):
        row=self.code.identify_row(e.y)
        if row: self.command("b 0x"+self.code.item(row,"values")[0])

    def remove(self,e):
        row=self.points.identify_row(e.y)
        if row: self.command("d "+self.points.item(row,"values")[0])

    def submit(self):
        s=self.input.get().strip()
        self.input.delete(0,"end")
        self.command(s)

    def command(self,s):
        if not self.session or not s.strip(): return
        s=s.strip()
        if s.split()[0]=="q": self.close(); return
        if s.split()[0]=="c": self.toggle(); return
        if s.split()[0] in ("run","si") and any(x.isdecimal() and (len(x)>6 or int(x)>100000) for x in s.split()[1:]):
            self.log("For long runs use F5 to allow pausing.")
            return
        self.stop()
        self.log("(temu) "+s,"cmd")
        self.log(self.session.ask(s))
        self.refresh()

    def stop(self):
        self.running=False
        self.ticks+=1
        self.play.configure(text="继续   F5")

    def toggle(self):
        if not self.session: return
        if self.running:
            self.stop()
            self.refresh()
            return
        self.log("(temu) c","cmd")
        self.running=True
        self.play.configure(text="暂停   F5")
        self.batch(self.ticks)

    def batch(self,token):
        if not self.running or token!=self.ticks: return
        msg=self.session.ask("run 1024")
        if msg:
            self.log(msg)
            self.stop()
        self.refresh()
        if self.running: self.root.after(20,self.batch,token)

    def close(self):
        self.stop()
        if self.session: self.session.close()
        if self.images: self.images.cleanup()
        self.root.destroy()


if __name__=="__main__":
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    root=tk.Tk()
    Debugger(root,sys.argv[1:])
    root.mainloop()
