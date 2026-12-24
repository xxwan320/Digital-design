#pragma once
#include "common.h"
#define ENTRY_START 0x80000000u
#define SEG_SIZE 65536u
/* Course DRAM capacity and the smaller address window visible to Lab 3. */
#define HW_MEM_SIZE (128u * 1024u * 1024u)
#define IMAGE_SIZE (2u * SEG_SIZE)
void init_ddr3(void);
uint32_t dram_read(uint32_t addr, size_t len);
void dram_write(uint32_t addr, size_t len, uint32_t data);
extern uint8_t *hw_mem;
extern uint32_t text_size;
bool mapped(uint32_t addr, size_t len);
uint32_t mem_read(uint32_t addr, size_t len);
void mem_write(uint32_t addr, size_t len, uint32_t value);
bool load_images(const char *code, const char *data);
