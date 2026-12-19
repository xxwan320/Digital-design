# TEMU · 32 位 RISC 指令集仿真器

数字设计实验三，第一组，MiniMIPS32 Lite。以[课程框架](https://gitee.com/wjztju/minimip32-lite)的 TEMU 目录（56fc622）为基础。命令行和 Tk 图形界面共用 C 核心。

## 运行

在本目录打开终端。需要 Python 3.8 以上、支持 C11 的 GCC 和图形界面所需的 Tkinter。Windows 可用 MinGW，若编译器不在 PATH 中，可用环境变量 CC 指向 gcc.exe。下列命令分别启动图形界面、启动命令行、运行测试。

```powershell
python build.py gui
python build.py run
python build.py test
```

Linux 下可用 `make gui`、`make run`、`make test`。首次运行自动汇编第一组程序。已有 inst.bin 时沿用该文件，显式指定 inst.bin 时也会加载同目录的 data.bin，缺省时数据段清零。需要替换数据时可运行 `python build.py run inst.bin other.bin`。图形界面可直接载入 .S 或 inst.bin。F7 单步，F5 继续或暂停，双击指令设断点，双击监视点或断点删除。绿色标出下一条指令和数值发生变化的寄存器。

## 第一组验收

必做指令为 ori、lui、addu、bne、lw、sw、andi、or、xor、addiu、beq、lb、sb、sll。随机指令为 add、srlv、jalr（1、4、1）。在第一组程序中依次输入下面的命令。

```text
si 4
info r
w *0x80010000
c
c
info w
x 2 $s0
d 0
b 0x8000005c
c
si
p $ra
d 0
c
p $v0 == 1 && $s5 == 255
```

- 第四条 add 把 129 和 −1 相加，得到 $t2 = 0x80。两次继续分别停在 sw 和 sb 之后，第一个字从 0 变成 0x80，再变成 0xff80。
- srlv 取 36 的低五位，将 0xffffffff 逻辑右移 4 位，得到 $s3 = 0x0fffffff。
- jalr 在 0x8000005c 写入 $ra = 0x80000064。默认执行一条延迟槽指令，若配套处理器不使用延迟槽，可用 `python build.py run --no-delay`，此时链接地址为 PC + 4。
- 默认设置下程序停在 0x80000068，最后的表达式值为 1。golden_trace.txt 有 18 行，三列依次为指令 PC、寄存器编号和写入值，均为十六进制。只记录对非零通用寄存器的写回。复位或重新加载会清空轨迹，需要保存时先导出。

## 切换程序

```text
python assemble.py mips_sc/src/logic.S
python build.py run
python assemble.py mips_sc/src/mem.S
python build.py run
python assemble.py mips_sc/src/group1.S
```

内置汇编器支持本实验子集、标签、li、nop、.word 和 HIT_GOOD_TRAP。Linux 也可运行 `make -C mips_sc USER_PROGRAM=mem`。如已安装课程交叉工具链，可选用 `make -C mips_sc cross USER_PROGRAM=group1`。

32 个通用寄存器，$zero 固定为 0。小端序，代码段和数据段各 64 KiB，起始地址分别为 0x80000000 和 0x80010000。表达式以 32 位无符号数求值，支持寄存器名或编号、十进制和十六进制、括号、算术、移位、位运算、比较、逻辑短路及按字解引用。输入 help 查看命令，reset 复位，q 退出。
