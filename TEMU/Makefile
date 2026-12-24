include mips_sc/src/Makefile.testcase
CC ?= gcc
PYTHON ?= python3
INC = -Itemu/include -Itemu/include/cpu -Itemu/include/memory -Itemu/include/monitor
SRC = $(wildcard temu/src/*.c temu/src/*/*.c)
HDR = $(wildcard temu/include/*.h temu/include/*/*.h)
CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Werror -Wno-unused-parameter
.PHONY: all run gui test demo clean clean-temu
all: build/temu
build/temu: $(SRC) $(HDR)
	mkdir -p build
	$(CC) $(CFLAGS) $(INC) $(SRC) -o $@
demo:
	$(PYTHON) assemble.py mips_sc/src/$(USER_PROGRAM).S
run: all
	@test -f inst.bin || $(MAKE) demo
	./build/temu
gui: all
	@test -f inst.bin || $(MAKE) demo
	$(PYTHON) gui.py
test: all
	$(PYTHON) test.py
.PHONY: framework
framework: $(SRC) $(HDR) verify/framework.c
	mkdir -p build/framework
	$(CC) $(CFLAGS) $(INC) $(filter-out temu/src/main.c,$(SRC)) verify/framework.c -o build/framework/probe
	$(PYTHON) assemble.py mips_sc/src/group1.S --out build/framework
	cd build/framework && ./probe

clean-temu:
	rm -f build/temu build/temu.exe build/framework/probe build/framework/probe.exe
	rm -f build/framework/inst.bin build/framework/data.bin build/framework/golden_trace.txt
clean: clean-temu
	rm -f inst.bin data.bin golden_trace.txt
	$(PYTHON) -c "import pathlib,re; [p.unlink() for p in pathlib.Path('.').glob('golden_trace_*.txt') if re.fullmatch('golden_trace_[0-9]+[.]txt',p.name) and p.is_file()]"
	$(MAKE) -C mips_sc clean
