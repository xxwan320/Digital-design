include src/Makefile.testcase
CROSS_COMPILE ?= mips-sde-elf-
PYTHON ?= python3
.PHONY: all cross clean
all:
	$(PYTHON) ../assemble.py src/$(USER_PROGRAM).S --out ..
cross:
	mkdir -p build
	$(CROSS_COMPILE)gcc -mips1 -mfp32 -EL -G0 -mno-abicalls -fno-pic -c src/$(USER_PROGRAM).S -o build/test.o
	$(CROSS_COMPILE)ld -EL -T default.ld build/test.o -o build/test.elf
	$(CROSS_COMPILE)objcopy -O binary -j .text build/test.elf ../inst.bin
	$(CROSS_COMPILE)objcopy -O binary -j .data build/test.elf ../data.bin
clean:
	rm -f build/test.o build/test.elf
