#pragma once
#include "common.h"
#define ENTRY_START 0x80000000u
#define SEG_SIZE 65536u
#define HW_MEM_SIZE (2u * SEG_SIZE)
extern uint8_t *hw_mem;
extern uint32_t text_size;
bool mapped(uint32_t addr, size_t len);
uint32_t mem_read(uint32_t addr, size_t len);
void mem_write(uint32_t addr, size_t len, uint32_t value);
bool load_images(const char *code, const char *data);
