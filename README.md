# Digital-design

数字设计课程第一组实验仓库。

## 实验三 · 32 位 RISC 指令集仿真器

我们在 TEMU 框架上实现了 MiniMIPS32 Lite 仿真器，支持 14 条必做指令和第一组分配的 `add`、`srlv`、`jalr`，共 17 条指令。可以单步执行程序、查看寄存器和内存、设置断点和监视点，并导出 Golden Trace，用于核对后续处理器的寄存器写回结果。

### 运行方法

需要 Python 3.8 或更高版本，以及支持 C11 的 GCC 或 Clang。图形界面还需要 Tkinter。

在仓库根目录打开终端，执行以下命令启动图形界面。

```shell
cd TEMU
python build.py gui
```

首次运行会自动汇编第一组示例程序。按 F7 单步执行，按 F5 继续或暂停。双击指令可以设置断点。

在 `TEMU` 目录下，运行 `python build.py run` 进入命令行，运行 `python build.py test` 执行测试。
