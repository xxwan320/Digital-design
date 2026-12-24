# TEMU · 32 位 RISC 指令集仿真器

数字设计实验三，第一组，MiniMIPS32 Lite。以课程框架 minimip32-lite 的 TEMU 目录（56fc622）为基础。命令行和 Tk 图形界面共用 C 核心。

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
- 默认设置下程序停在 0x80000068，最后的表达式值为 1。golden_trace.txt 有 18 行，三列依次为指令 PC、寄存器编号和写入值，均为十六进制。只记录对非零通用寄存器的写回。复位只清空本会话的轨迹。需要长期保存时，请在复位、换程序或退出前另存。

## 切换程序

```text
python assemble.py mips_sc/src/logic.S
python build.py run
python assemble.py mips_sc/src/mem.S
python build.py run
python assemble.py mips_sc/src/group1.S
```

内置汇编器支持本实验子集、标签、li、nop、.word 和 HIT_GOOD_TRAP。Linux 也可运行 `make -C mips_sc USER_PROGRAM=mem`。检测到课程工具链时默认走交叉编译，否则使用内置汇编器。强制交叉编译可用 `make -C mips_sc cross USER_PROGRAM=group1`。

32 个通用寄存器，$zero 固定为 0。小端序，代码段和数据段各 64 KiB，起始地址分别为 0x80000000 和 0x80010000。表达式以 32 位无符号数求值，支持寄存器名或编号、十进制和十六进制、括号、算术、移位、位运算、比较、逻辑短路及按字解引用。输入 help 查看命令，reset 复位，q 退出。

## 课程框架与编译

在 TEMU 下执行以下命令。`make framework` 在 build/framework 内单独检查原始 C 接口、两级译码表、监视点链表、跨行访存和复位重载，与 28 项回归测试分开统计。

```sh
cd mips_sc
make
cd ..
make run
make framework
```

- 默认程序为 group1。替换时用 `make -C mips_sc USER_PROGRAM=logic` 或 `USER_PROGRAM=mem`，再执行 `make run`。用 `make -C mips_sc builtin` 强制内置汇编。
- 交叉编译默认前缀为 `mips-sde-elf-`，允许覆盖 CROSS_COMPILE 和 MIPS_CC。交叉编译会在 mips_sc/build 中生成 ELF 和 .asm。两种 make 路径均在 TEMU 生成 inst.bin、data.bin，并在 mips_sc/build 生成按课程字节顺序排列的 _inst.coe、_data.coe。交叉工具链可能在段尾补齐对齐字节。报告中的 31 个指令字和 8 字节数据对应内置汇编器。
- exec 通过 opcode_table 和 _2byte_opcode_table 分派指令。cpu_exec(n) 用于原始调用，cpu_exec_ex 控制打印。断点及监视点使用同一个 32 项节点池，按编号管理有效链表和空闲链表。Linux 用 POSIX 正则识别寄存器名，Windows 使用字符扫描，两端共用优先级求值器。
- 存储器保留课程 DDR3 行缓冲和 8 字节突发访问，底层容量按 memory.h 设为 128 MiB。CPU 与调试器只允许访问本实验的两个 64 KiB 段，重新加载镜像会使旧行缓冲失效。

## 调试与复测

- 同目录启动多个实例时，启动行 Trace 显示各自文件名。首个实例写 golden_trace.txt，其他实例自动选择 golden_trace_1.txt 等空闲名称。关闭后名称可以复用。GUI 只显示最近 200 行，导出保存全部记录，另存时请避开这些保留文件名。
- 代码段和数据段固定，.text 和 .data 不带地址。分支的符号目标必须在代码段。.word 至少跟一个值，访存指令按 lw $t0, -4($sp) 的形式书写。内置汇编器将 li 展开成两条指令，启用延迟槽时请把它移出延迟槽。
- 无延迟槽时先执行 `python assemble.py mips_sc/src/group1.S --no-delay`，再执行 `python build.py run --no-delay`。图形界面用 `python build.py gui --no-delay`。已有镜像会直接沿用，切换模式或换源码后请重新汇编。第一组两种模式均有 18 条写回，关闭延迟槽后执行 25 步，$ra 为 0x80000060。
- 完整测试共 28 项，其中 4 项操作 Tk 控件。Linux 无桌面时可使用已安装的 Tkinter 和 Xvfb 运行 `xvfb-run -a make test`。若输出显示 skipped，说明图形测试未完整执行。测试使用独立临时目录。
- 使用 `make clean` 前请退出同目录下的所有实例，先将要保留的轨迹另存为其他名称。

### 环境与断点复测

Ubuntu 22.04 的系统 Python 需要 python3-tk，使用虚拟显示时另需 xvfb 和 xauth。在 Windows 上更换 MinGW 版本后先用 `python build.py build` 强制重编译，再用 `python build.py test` 确认 28 项均通过。旧版 MinGW 对文件流函数的声明已在 monitor.c 中单独处理，保留 C11 和编译警告检查。

加载 group1.S，默认开启延迟槽。依次执行 `reset`、`w *0x80010000`、`b 0x8000005c`，再连续三次执行 `run 100`。前两次因内存变化暂停，第三次停在 jalr 之前，21 步、15 条写回。单步后 $ra 为 0x80000064，再继续到结束时为 27 步、18 条写回。

### 可选的 Vivado 对拍

在 TEMU 目录运行 `python verify/check.py`。若 Vivado 命令不在 PATH 中，可追加 `--bin "D:/Xilinx/Vivado/2018.3/bin"`，按实际安装位置调整。仅使用仿真器时无需 Vivado。

verify/tb_group1.sv 包含第一组综合程序的指令级模型与比较逻辑。脚本在临时目录重新编译、汇编并生成参考轨迹，正常运行应显示 GROUP1_PASS。两次独立反例分别修改第 4 条记录的数据和寄存器编号，均应显示 TRACE_MISMATCH，索引 3、PC 8000000c、时刻 110 ns。三项符合预期后，正常的 program.hex、data.hex、golden_trace.txt、group1.vcd 和 group1.wdb 写入 build/xsim。测试台只验证该程序的动态执行路径。
