include src/Makefile.testcase
CROSS_COMPILE ?= mips-sde-elf-
TESTCASE_SRC_DIR ?= src/
TESTCASE_BUILD_DIR ?= build/
PYTHON ?= python3
HOSTCC ?= cc
MIPS_CC ?= $(CROSS_COMPILE)gcc
LD := $(CROSS_COMPILE)ld
OBJCOPY := $(CROSS_COMPILE)objcopy
OBJDUMP := $(CROSS_COMPILE)objdump
BASE := $(TESTCASE_BUILD_DIR)$(USER_PROGRAM)
SRC := $(TESTCASE_SRC_DIR)$(USER_PROGRAM).S

.PHONY: all cross builtin clean
# Use the course toolchain when installed. Explicit cross never falls back.
all: $(if $(shell command -v $(MIPS_CC) 2>/dev/null),cross,builtin)

cross: $(TESTCASE_BUILD_DIR)convert
	$(MIPS_CC) -mips1 -mfp32 -EL -G0 -mno-abicalls -fno-pic -c $(SRC) -o $(BASE).o
	$(LD) -EL -T default.ld $(BASE).o -o $(BASE)
	$(OBJDUMP) -alD $(BASE) > $(BASE).asm
	$(OBJCOPY) -O binary -j .text $(BASE) ../inst.bin
	$(OBJCOPY) -O binary -j .data $(BASE) ../data.bin
	$(MAKE) coe

builtin: $(TESTCASE_BUILD_DIR)convert
	$(PYTHON) ../assemble.py $(SRC) --out ..
	$(MAKE) coe

.PHONY: coe
coe: $(TESTCASE_BUILD_DIR)convert
	$(TESTCASE_BUILD_DIR)convert ../inst.bin ../data.bin
	mv inst_rom.coe $(BASE)_inst.coe
	mv data_ram.coe $(BASE)_data.coe

$(TESTCASE_BUILD_DIR)convert: convert.c
	mkdir -p $(TESTCASE_BUILD_DIR)
	$(HOSTCC) -std=c11 -Wall -Wextra -Werror $< -o $@

clean:
	rm -f build/convert build/test.o build/test.elf inst_rom.coe data_ram.coe
	rm -f $(BASE) $(BASE).o $(BASE).asm $(BASE)_inst.coe $(BASE)_data.coe
