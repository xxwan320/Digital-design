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
clean-temu:
	rm -f build/temu build/temu.exe
clean: clean-temu
	rm -f inst.bin data.bin golden_trace.txt
	$(MAKE) -C mips_sc clean
